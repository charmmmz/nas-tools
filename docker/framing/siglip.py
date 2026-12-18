"""Local composition hints from the Immich v2 SigLIP2 SO400M/16 384 visual export."""
import json
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from scipy.ndimage import gaussian_filter, uniform_filter
from scipy.special import softmax

_GRID = 24
_PATCHES = _GRID ** 2
_HEADS = 16
_WIDTH = 1152
_DIM = _WIDTH // _HEADS


def _sessions(directory):
    """Expose final attention and replay its projection, without writing to the model cache."""
    model = onnx.load(directory / "model.onnx", load_external_data=False)
    graph = model.graph
    locations = {field.value for tensor in graph.initializer for field in tensor.external_data
                 if field.key == "location"}
    if locations != {"model.safetensors"} or not (directory / "model.safetensors").is_file():
        raise ValueError("Expected Immich v2 visual weights")
    pool = next(node for node in reversed(graph.node) if node.op_type == "Attention")
    heads = {a.name: a.i for a in pool.attribute}
    if heads.get("q_num_heads") != _HEADS or heads.get("kv_num_heads") != _HEADS:
        raise ValueError("Incompatible pooling heads")
    values = {v.name: v for v in graph.value_info}
    q, k, v = pool.input
    pooled, = pool.output
    dims = [d.dim_value for d in values[k].type.tensor_type.shape.dim]
    if dims[1:] != [_PATCHES, _WIDTH] or graph.output[0].name != "image_embedding":
        raise ValueError("Expected SigLIP2 SO400M/16 384")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.add_session_config_entry("session.model_external_initializers_file_folder_path",
                                     str(directory.resolve()))

    def session():
        return ort.InferenceSession(model.SerializeToString(), sess_options=options,
                                    providers=["CPUExecutionProvider"])

    graph.output.extend(values[name] for name in (q, k, v, pooled))
    vision = session()
    # The second graph only contains the small head after the final attention layer.
    index = next(i for i, node in enumerate(graph.node) if pooled in node.output)
    del graph.node[:index + 1]
    needed = {name for node in graph.node for name in node.input}
    weights = [tensor for tensor in graph.initializer if tensor.name in needed]
    del graph.initializer[:]
    graph.initializer.extend(weights)
    del graph.input[:]
    graph.input.append(values[pooled])
    del graph.output[1:]
    del graph.value_info[:]
    return vision, session()


def _neighborhood(x):
    grid = x.reshape(_GRID, _GRID, -1)
    return (uniform_filter(grid, (3, 3, 1), mode="constant") * 9).reshape(x.shape)


def _interval(weights, trim, padding, minimum):
    cumulative = np.r_[0, np.cumsum(weights) / weights.sum()]
    lo, hi = np.interp([trim, 1 - trim], cumulative, np.linspace(0, 1, len(cumulative)))
    width = min(1., max(minimum, hi - lo + 2 * padding))
    start = np.clip((lo + hi - width) / 2, 0, 1 - width)
    return float(start), float(start + width)


def subject_region(impact, attention, correction, has_faces):
    """Downweight persistent positional peaks, then retain the main mass on both axes."""
    def corrected(data, name):
        median = np.median(data)
        if not np.isfinite(data).all() or median <= 0 or data.min() < 0:
            raise ValueError("Invalid patch map")
        return data / median * correction[name]

    effect = corrected(impact, "impact")
    focus = corrected(attention, "attention")
    focus = gaussian_filter(np.minimum(focus, np.percentile(focus, 98)), .9)
    heat = effect ** .84 * np.maximum(.001, focus) ** .16
    heat = gaussian_filter(np.minimum(heat, np.percentile(heat, 99.4)), .68)
    heat = np.maximum(0, heat - np.percentile(heat, 60))
    if heat.max() <= 1e-8:
        raise ValueError("No localized response")
    heat = (heat / heat.max()) ** 1.4
    # Faces already have headroom. Otherwise use a wider window for the entire subject.
    params = (.16, .035, .32) if has_faces else (.085, .056, .48)
    left, right = _interval(heat.sum(axis=0), *params)
    top, bottom = _interval(heat.sum(axis=1), *params)
    return left, top, right, bottom


def load_correction():
    # Per map: max(1, median_across_50(map / median(map))) ** -1.12.
    # The fixed prior avoids storing or accumulating per-library features.
    path = Path(__file__).with_name("calibration.json")
    return {k: np.asarray(v) for k, v in json.loads(path.read_text()).items()}


class SiglipFramer:
    def __init__(self, directory):
        self.vision, self.head = _sessions(Path(directory))
        self.correction = load_correction()

    def region(self, rgb, has_faces):
        image = np.frombuffer(rgb, dtype=np.uint8).reshape(1, 384, 384, 3)
        embedding, q, k, v, pool = self.vision.run(None, {"image": image})
        scores = np.einsum("hd,ihd->ih", q.reshape(_HEADS, _DIM), k.reshape(_PATCHES, _HEADS, _DIM))
        weights = softmax(scores / np.sqrt(np.float32(_DIM)), axis=0)
        weighted = weights[:, :, None] * v.reshape(_PATCHES, _HEADS, _DIM)
        actual = pool.reshape(1, _HEADS, _DIM)
        if not np.allclose(weighted.sum(axis=0), actual, atol=.003, rtol=0):
            raise ValueError("Unexpected attention pooling")
        # Drop each 3x3 group in turn and renormalize every attention head.
        # Only the final projection runs 576 times. The image encoder runs once.
        remaining = np.maximum(1e-6, 1 - _neighborhood(weights))
        pools = (actual - _neighborhood(weighted)) / remaining[:, :, None]
        batch = np.concatenate((pool, pools.reshape(_PATCHES, 1, _WIDTH)))
        projected, = self.head.run(None, {self.head.get_inputs()[0].name: batch})
        if not np.allclose(projected[0], embedding[0], atol=.0005, rtol=0):
            raise ValueError("Unexpected visual projection")
        impact = np.linalg.norm(projected[1:] - projected[0], axis=-1).reshape(_GRID, _GRID)
        attention = weights.mean(axis=1).reshape(_GRID, _GRID)
        return subject_region(impact, attention, self.correction, has_faces)
