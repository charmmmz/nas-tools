import assert from 'node:assert/strict'
import test from 'node:test'
import { timelineSteps } from '../src/activity.ts'

const at = new Date(2020, 11, 15, 12, 4, 11).getTime() / 1000
const event = (kind, time = at) => ({ kind, time, detail: kind === 'manual' ? '' : 'Qbittorrent' })
const job = { id: '1', name: 'Movie', state: 'Downloading', progress: 1 }

test('keeps server order and submission when events share a timestamp', () => {
  const steps = timelineSteps(
    [event('running', at + 220), event('queued', at + 4), event('submitted'), event('manual')],
    job,
  )
  assert.deepEqual(
    steps.map((s) => s.title),
    ['下载中', '排队中', '已提交下载', '手动添加'],
  )
  assert.deepEqual(
    steps.map((s) => s.time),
    ['12:07:51', '12:04:15', '12:04:11', '12:04:11'],
  )
  assert.equal(steps[0].detail, 'qBittorrent')
  assert.equal(steps[0].running.progress, 1)
  assert.equal(steps[3].detail, '')
})

test('groups dates and preserves historical starts and pauses after a resume', () => {
  const steps = timelineSteps([event('running'), event('paused'), event('running', at - 86400)], job)
  assert.deepEqual(
    steps.map((s) => Boolean(s.dateLabel)),
    [true, false, true],
  )
  assert.deepEqual(
    steps.map((s) => s.title),
    ['下载中', '已暂停', '开始下载'],
  )
  assert.deepEqual(
    steps.map((s) => Boolean(s.running)),
    [true, false, false],
  )
})

test('only shows measured progress when both the event and the downloader are running', () => {
  for (const live of [
    undefined,
    { ...job, progress: undefined },
    { ...job, noprogress: true },
    { ...job, state: 'Stoped' },
  ]) {
    assert.equal(timelineSteps([event('running')], live)[0].running, undefined)
  }
  for (const kind of ['queued', 'awaiting', 'paused', 'download_error', 'ready']) {
    assert.equal(timelineSteps([event(kind)], job)[0].running, undefined)
  }
  assert.equal(timelineSteps([event('running')], { ...job, progress: 0 })[0].running.progress, 0)
  assert.deepEqual(timelineSteps([]), [])
})
