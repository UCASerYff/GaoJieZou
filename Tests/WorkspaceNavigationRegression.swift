import AppKit
import Foundation

enum RhythmBundle {
    static let bundle = Bundle.main
    static let defaults = UserDefaults(suiteName: "com.gaojiezou.rhythm.workspace-regression")!
}

@main
struct WorkspaceNavigationRegression {
    static func main() {
        for section in RhythmSection.allCases {
            let workspace = section.workspace
            assert(workspace.section(for: section) == section)
            assert(workspace.tabs(for: section).contains(where: { $0 == section }) || section.workspace == .health || section == .collection,
                   "Every current section must remain reachable: \(section.rawValue)")
        }
        assert(RhythmWorkspace.allCases == [.today, .rhythm, .health, .playground])
        assert(RhythmSection.healthWater.workspace == .health)
        assert(RhythmWorkspace.rhythm.tabs(for: .longGoals).contains(.longGoals))
        assert(RhythmWorkspace.health.tabs(for: .healthWater).contains(.healthOverview))
        assert(RhythmWorkspace.health.tabs(for: .healthOverview) == [.healthOverview, .healthRecords, .healthTrends, .healthEvents])
        assert(RhythmWorkspace.health.tabs(for: .healthWater).contains(.healthRecords))
        assert(RhythmSection.destination(for: URL(string: "gaojiezou://health/records")!) == .healthRecords)
        assert(RhythmSection.destination(for: URL(string: "gaojiezou://health/water")!) == .healthWater)
        assert(RhythmWorkspace.playground.tabs(for: .farm) == [.farm, .pasture, .fishing, .healthIsland])
        assert(!RhythmWorkspace.playground.tabs(for: .farm).contains(.collection))
        assert(RhythmSection.collection.workspace == .playground)
        assert(RhythmSection.destination(for: URL(string: "gaojiezou://health/water")!)?.workspace == .health)
        assert(RhythmSection.destination(for: URL(string: "gaojiezou://today")!) == .today)
        assert(RhythmSection.destination(for: URL(string: "gaojiezou://longGoals")!) == .longGoals)
        for raw in ["footprints", "footprintsTrips", "footprintsTimeline", "footprintsResidentCity", "footprintsTrain"] {
            assert(RhythmSection(rawValue: raw) == nil, "A retired stored selection must use the scene default")
        }
        for link in ["gaojiezou://footprints/map", "gaojiezou://footprints/train",
                     "gaozuji://footprints/train", "gaoxingcheng://footprints/train", "gaojiezou://unknown"] {
            assert(RhythmSection.destination(for: URL(string: link)!) == nil)
        }
        print("PASS Workspace: current sections and deep links, retired routes ignored")
    }
}
