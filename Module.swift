import SwiftUI
import Foundation

public final class RhythmBundleMarker: NSObject {}
enum RhythmBundle {
    static let bundle = Bundle(for: RhythmBundleMarker.self)
    static let defaults = UserDefaults(suiteName: ProcessInfo.processInfo.environment["GAOQINIANSAN_INTEGRATION_TEST"] == "1" ? "com.gaojiezou.rhythm.test.Rhythm" : "com.gaojiezou.rhythm.Rhythm") ?? .standard
}

@MainActor private enum RhythmRuntime {
    static let store = RhythmStore()
    static let settings = RhythmSettings()
}

/// The application owns termination, including when no content view is alive.
@MainActor public enum RhythmApplicationLifecycle {
    @discardableResult
    public static func prepareForTermination() -> Bool {
        RhythmRuntime.store.prepareForTermination()
    }

    public static func refreshWidgetPublication() {
        RhythmRuntime.store.maintainWidgetPublication(force: true)
    }

    /// Installation-time publication from the existing archive. This does not
    /// initialize the runtime, create a window, or modify the main library.
    public static func publishSavedWidgetSnapshot(libraryDirectory: URL? = nil, widgetDirectory: URL? = nil) -> Bool {
        let bundle = Bundle(for: RhythmBundleMarker.self)
        return RhythmPersistence(
            libraryDirectory: libraryDirectory,
            widgetSnapshotURL: widgetDirectory?.appendingPathComponent("library.json"),
            sourceVersion: bundle.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String,
            sourceBuild: bundle.object(forInfoDictionaryKey: "CFBundleVersion") as? String
        ).publishCurrentLibrary()
    }

    public static var usesEnglish: Bool { GQNSLanguage.isEnglish }

    public static func backgroundSnapshot() -> RhythmBackgroundSnapshot {
        let store = RhythmRuntime.store
        if store.loadFailed { return .init(phase: .dataUnavailable, elapsedSeconds: 0) }
        if let focus = store.activeFocus {
            let phase: RhythmBackgroundSnapshot.Phase = focus.segmentStartedAt != nil
                ? .focusing : (focus.pausedForSystem ? .systemPaused : .paused)
            let estimatedMinutes = focus.linkedActionID.flatMap { id in
                store.shortActions.first { $0.id == id }?.estimatedMinutes
            }
            let targetMinutes = estimatedMinutes.flatMap { $0 > 0 ? $0 : nil }
            return .init(phase: phase, elapsedSeconds: store.focusElapsed(), focusTargetMinutes: targetMinutes)
        }
        if store.activeSleep != nil { return .init(phase: .sleeping, elapsedSeconds: store.sleepElapsed()) }
        return .init(phase: .idle, elapsedSeconds: 0)
    }

    public static func toggleFocusPause() {
        let store = RhythmRuntime.store
        guard !store.loadFailed, let focus = store.activeFocus else { return }
        if focus.segmentStartedAt == nil { store.resumeFocus() }
        else { store.pauseFocus() }
    }

    public static func warmup() {
        RhythmFormatters.warmup()
        _ = NSDatePicker().intrinsicContentSize
    }
}

public struct RhythmBackgroundSnapshot {
    public enum Phase: String { case idle, focusing, paused, systemPaused, sleeping, dataUnavailable }
    public let phase: Phase
    public let elapsedSeconds: TimeInterval
    public let focusTargetMinutes: Int?

    init(phase: Phase, elapsedSeconds: TimeInterval, focusTargetMinutes: Int? = nil) {
        self.phase = phase
        self.elapsedSeconds = elapsedSeconds
        self.focusTargetMinutes = focusTargetMinutes
    }
}

public struct RhythmModuleView: View {
    public static func acceptsRoute(_ url: URL) -> Bool { RhythmSection.destination(for: url) != nil }

    @ObservedObject private var store = RhythmRuntime.store
    @ObservedObject private var settings = RhythmRuntime.settings
    private let route: URL?
    private let routeRevision: Int
    public init(route: URL? = nil, routeRevision: Int = 0) {
        self.route = route
        self.routeRevision = routeRevision
    }
    public var body: some View {
        ContentView(route: route, routeRevision: routeRevision)
            .environmentObject(store)
            .environmentObject(settings)
            .environment(\.locale, settings.language.locale)
            .onReceive(DistributedNotificationCenter.default().publisher(for:Notification.Name("GaoSeries.health.sleepReward"))) { note in
                NotificationCenter.default.post(name:note.name,object:nil,userInfo:note.userInfo)
            }
    }
}

/// 搞节奏设置页（app 级设置中心嵌入用）：内容与模块原设置 sheet 完全一致，
/// store/settings 由 framework 内 singleton 注入，外部嵌入无需提供环境对象。
public struct RhythmSettingsView: View {
    @ObservedObject private var store = RhythmRuntime.store
    @ObservedObject private var settings = RhythmRuntime.settings
    public init() {}
    public var body: some View {
        RhythmSettingsPanelView()
            .environmentObject(store)
            .environmentObject(settings)
            .environment(\.locale, settings.language.locale)
    }
}
