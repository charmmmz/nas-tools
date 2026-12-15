import SwiftUI

enum Cinema {
    static let paper = color(0xf7f6f1, 0x171817)
    static let surface = color(0xfdfcf8, 0x222321)
    static let wash = color(0xebeae3, 0x292a28)
    static let mark = color(0x373730, 0xdfded5)
    static let ink = color(0x22221f, 0xf3f1e9)
    static let quiet = color(0x65645d, 0xb3b2aa)
    static let line = color(0xdeddd4, 0x3c3c37)
    static let accent = color(0xb83b19, 0xff906a)
    static let vermilion = color(0xe84b20, 0xff764b)

    private static func color(_ light: Int, _ dark: Int) -> Color {
        Color(
            uiColor: UIColor { traits in
                let hex = traits.userInterfaceStyle == .dark ? dark : light
                return UIColor(
                    red: CGFloat(hex >> 16) / 255, green: CGFloat(hex >> 8 & 255) / 255,
                    blue: CGFloat(hex & 255) / 255, alpha: 1)
            })
    }

    static func heading(_ size: CGFloat = 29) -> Font {
        if UIFont(name: "STSongti-SC-Bold", size: size) != nil {
            return .custom("STSongti-SC-Bold", size: size, relativeTo: .title)
        }
        return .custom("Baskerville-SemiBold", size: size, relativeTo: .title).weight(.semibold)
    }
}

struct CinemaWordmark: View {
    var height: CGFloat = 34

    var body: some View {
        Image("Row9Wordmark")
            .renderingMode(.original)
            .resizable()
            .scaledToFit()
            .frame(height: height)
            .fixedSize(horizontal: true, vertical: false)
            .accessibilityLabel("Row 9")
    }
}

struct AppearanceButton: View {
    @AppStorage("row9.appearance") private var appearance = "system"
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        Button {
            appearance = scheme == .light ? "dark" : "light"
        } label: {
            Label("切换明暗主题", systemImage: scheme == .light ? "moon" : "sun.max")
                .labelStyle(.iconOnly)
        }
        .contextMenu {
            Button("跟随系统") { appearance = "system" }
        }
    }
}

struct OrbitMark: View {
    var body: some View {
        ZStack {
            ForEach([-54.0, -31.0, -7.0], id: \.self) { degrees in
                Ellipse().stroke(lineWidth: 0.85).frame(width: 60, height: 21)
                    .rotationEffect(.degrees(degrees))
            }
            Circle().stroke(lineWidth: 0.9).frame(width: 40)
            Circle().frame(width: 8)
            Circle().frame(width: 5).offset(x: 15, y: -22)
        }
        .frame(width: 64, height: 54)
        .foregroundStyle(Cinema.vermilion)
        .accessibilityHidden(true)
    }
}

struct SectionHeading: View {
    let title: String
    let eyebrow: String
    var detail: String = ""
    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            HStack(spacing: 10) {
                Text(eyebrow)
                if !detail.isEmpty {
                    Rectangle().frame(width: 25, height: 1)
                    Text(detail).monospacedDigit()
                }
            }
            .font(.caption.weight(.semibold)).tracking(1.5)
            .foregroundStyle(Cinema.accent)
            Text(title).font(Cinema.heading()).foregroundStyle(Cinema.ink)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct CinemaFilter<Value: Hashable>: View {
    let items: [(Value, String)]
    @Binding var selection: Value
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        ScrollView(.horizontal) {
            HStack(spacing: 2) {
                ForEach(items, id: \.0) { value, title in
                    Button {
                        selection = value
                    } label: {
                        Text(title)
                            .font(.subheadline.weight(.medium))
                            .padding(.horizontal, 14).padding(.vertical, 8)
                            .foregroundStyle(selection == value ? Cinema.paper : Cinema.quiet)
                            .background(selection == value ? Cinema.ink : .clear, in: Capsule())
                            .frame(minHeight: 44)
                    }
                    .buttonStyle(.plain)
                    .animation(reduceMotion ? nil : .easeOut(duration: 0.18), value: selection == value)
                    .accessibilityAddTraits(selection == value ? .isSelected : [])
                }
            }
        }
        .scrollIndicators(.hidden)
    }
}
