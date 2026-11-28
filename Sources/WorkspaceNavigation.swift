import Foundation

/// Active leaf identifiers remain stable for scene storage and deep links.
enum RhythmWorkspace: String, CaseIterable, Identifiable {
    case today, rhythm, health, playground

    var id: String { rawValue }

    var title: String {
        switch self {
        case .today: RhythmLocalization.text("今天")
        case .rhythm: RhythmLocalization.text("节奏")
        case .health: RhythmLocalization.text("健康")
        case .playground: RhythmLocalization.text("乐园")
        }
    }

    var symbol: String {
        switch self {
        case .today: "sun.max.fill"
        case .rhythm: "timer"
        case .health: "heart.fill"
        case .playground: "leaf.fill"
        }
    }

    var subtitle: String {
        switch self {
        case .today: RhythmLocalization.text("把今天，过成自己的节奏。")
        case .rhythm: RhythmLocalization.text("专注、习惯与每一个小目标")
        case .health: RhythmLocalization.text("照顾身体，不必成为负担。")
        case .playground: RhythmLocalization.text("认真生活，也尽情生长。")
        }
    }

    var defaultSection: RhythmSection {
        switch self {
        case .today: .today
        case .rhythm: .focus
        case .health: .healthOverview
        case .playground: .farm
        }
    }

    func section(for selection: RhythmSection) -> RhythmSection { selection }

    func tabs(for selection: RhythmSection) -> [RhythmSection] {
        switch self {
        case .today:
            return [.today]
        case .rhythm:
            return [.focus, .sleep, .habits, .chores, .longGoals, .shortActions, .statistics]
        case .health:
            return [.healthOverview, .healthRecords, .healthTrends, .healthEvents]
        case .playground:
            return RhythmSection.rewardPages
        }
    }
}

extension RhythmSection {
    var workspace: RhythmWorkspace {
        if self == .today { return .today }
        if Self.healthPages.contains(self) { return .health }
        if Self.rewardPages.contains(self) || self == .collection { return .playground }
        return .rhythm
    }
}
