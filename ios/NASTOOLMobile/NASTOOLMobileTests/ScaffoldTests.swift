import XCTest
@testable import NASTOOLMobile

final class ScaffoldTests: XCTestCase {
    func testAppTabContainsExpectedPrimaryTabs() {
        XCTAssertEqual(AppTab.allCases.map(\.title), ["Home", "Downloads", "Query", "Subscriptions", "Settings"])
    }

    func testSearchHistoryRowsUseSwipeIconActionsWithoutTopSearchButton() throws {
        let source = try appSource("Features/Search/SearchView.swift")
        let leadingActions = try XCTUnwrap(source.slice(from: ".swipeActions(edge: .leading", to: ".swipeActions(edge: .trailing"))
        let trailingActions = try XCTUnwrap(source.slice(from: ".swipeActions(edge: .trailing", to: "if !store.results.isEmpty"))

        XCTAssertFalse(source.contains("ToolbarItem(placement: .topBarTrailing)"))
        XCTAssertFalse(source.contains(".accessibilityLabel(\"Search\")"))
        XCTAssertTrue(leadingActions.contains("Image(systemName: \"arrow.clockwise\")"))
        XCTAssertTrue(leadingActions.contains(".accessibilityLabel(\"Search Again\")"))
        XCTAssertTrue(trailingActions.contains("Image(systemName: \"trash\")"))
        XCTAssertTrue(trailingActions.contains(".accessibilityLabel(\"Delete History\")"))
    }

    func testSearchViewDoesNotShowQueryHistoryWording() throws {
        let source = try appSource("Features/Search/SearchView.swift")

        XCTAssertFalse(source.contains("\"Query History\""))
    }

    func testSearchStatusUsesContentBannerInsideList() throws {
        let source = try appSource("Features/Search/SearchView.swift")
        let listBody = try XCTUnwrap(source.slice(from: "List {", to: ".scrollContentBackground"))

        XCTAssertTrue(listBody.contains("if let statusToast"))
        XCTAssertTrue(listBody.contains("SearchStatusBanner(content: statusToast)"))
        XCTAssertTrue(listBody.contains(".listRowInsets"))
        XCTAssertFalse(source.contains(".overlay(alignment: .top)"))
        XCTAssertFalse(source.contains("SearchTopToastHost"))
        XCTAssertTrue(source.contains("SearchStatusBanner"))
        XCTAssertTrue(source.contains(".transition(.move(edge: .top).combined(with: .opacity))"))
    }

    func testSearchSubmittedBannerAutoDismisses() throws {
        let source = try appSource("Features/Search/SearchView.swift")
        let bodyShell = try XCTUnwrap(source.slice(from: "var body: some View", to: ".navigationTitle(\"Query\")"))

        XCTAssertTrue(bodyShell.contains("SearchStatusBanner(content: statusToast)"))
        XCTAssertFalse(bodyShell.contains("ZStack(alignment: .top)"))
        XCTAssertFalse(source.contains(".ignoresSafeArea(.container, edges: .top)"))
        XCTAssertTrue(source.contains(".task(id: statusToast)"))
        XCTAssertTrue(source.contains("guard statusToast?.kind == .success else"))
        XCTAssertTrue(source.contains("try? await Task.sleep(nanoseconds: 2_400_000_000)"))
        XCTAssertTrue(source.contains("store.dismissStatusMessage()"))
    }

    func testSearchStatusBannerLivesBeforeOtherListSections() throws {
        let source = try appSource("Features/Search/SearchView.swift")
        let listLeadingContent = try XCTUnwrap(source.slice(from: "List {", to: "if store.selectedHistory != nil"))

        XCTAssertTrue(listLeadingContent.contains("if let statusToast"))
        XCTAssertTrue(listLeadingContent.contains("SearchStatusBanner(content: statusToast)"))
        XCTAssertFalse(source.contains("SearchTopToastPlacement"))
        XCTAssertFalse(source.contains("minimumTopPadding"))
    }

    func testSearchViewSupportsPullToRefreshHistory() throws {
        let source = try appSource("Features/Search/SearchView.swift")
        let refreshable = try XCTUnwrap(source.slice(from: ".refreshable {", to: ".task {"))

        XCTAssertTrue(refreshable.contains("await store.loadHistory()"))
        XCTAssertFalse(refreshable.contains("await store.submitSearch()"))
        XCTAssertFalse(refreshable.contains("await store.searchResources"))
    }

    func testSearchResultsOpenCardSheetInsteadOfInlineDisclosure() throws {
        let source = try appSource("Features/Search/SearchView.swift")
        let resultsSection = try XCTUnwrap(source.slice(from: "if !store.results.isEmpty", to: "if !store.isSearching"))
        let resultCard = try XCTUnwrap(source.slice(from: "private struct SearchResourceResultCard", to: "struct SearchTorrentGroupExpansionState"))

        XCTAssertTrue(source.contains("@State private var presentedResult: SearchMediaResult?"))
        XCTAssertTrue(source.contains(".sheet(item: $presentedResult)"))
        XCTAssertTrue(resultsSection.contains("presentedResult = result"))
        XCTAssertTrue(resultsSection.contains("SearchResourceResultSummary"))
        XCTAssertFalse(resultsSection.contains("SearchResourceResultRow"))
        XCTAssertTrue(resultCard.contains("SearchResourceResultDetailView"))
        XCTAssertFalse(resultCard.contains("DisclosureGroup"))
    }

    func testResultCardDoesNotShowExplicitCloseButton() throws {
        let source = try appSource("Features/Search/SearchView.swift")
        let resultCard = try XCTUnwrap(source.slice(from: "private struct SearchResourceResultCard", to: "struct SearchTorrentGroupExpansionState"))

        XCTAssertFalse(resultCard.contains("xmark.circle.fill"))
        XCTAssertFalse(resultCard.contains(".accessibilityLabel(\"Close\")"))
    }

    func testHistoryRowsOpenFirstResultCardDirectly() throws {
        let source = try appSource("Features/Search/SearchView.swift")
        let historyRowAction = try XCTUnwrap(source.slice(from: "ForEach(store.histories)", to: ".swipeActions(edge: .leading"))

        XCTAssertTrue(historyRowAction.contains("await store.openHistoryResultCard(history)"))
        XCTAssertTrue(historyRowAction.contains("presentedResult = result"))
        XCTAssertFalse(historyRowAction.contains("await store.openHistory(history)"))
    }

    func testDownloadsViewShowsRecentCompletedSection() throws {
        let source = try appSource("Features/Downloads/DownloadsView.swift")

        XCTAssertTrue(source.contains("\"Recently Completed\""))
        XCTAssertTrue(source.contains("CompletedDownloadTaskRow"))
        XCTAssertTrue(source.contains("store.completedTasks"))
    }

    func testWidgetExtensionAllowsLocalNetworkingForLiveActivityPosterProxy() throws {
        let info = try widgetInfoPlist()
        let ats = try XCTUnwrap(info["NSAppTransportSecurity"] as? [String: Any])

        XCTAssertEqual(ats["NSAllowsLocalNetworking"] as? Bool, true)
    }

    func testDownloadLiveActivityUsesCompactNASAlignedLockScreenLayout() throws {
        let source = try widgetSource("NASTOOLMobileWidgets.swift")
        let view = try XCTUnwrap(source.slice(from: "private struct DownloadLiveActivityView", to: "private struct DownloadPosterBackdrop"))

        XCTAssertTrue(source.contains("enum LiveActivityLayout"))
        XCTAssertTrue(source.contains("static let lockScreenPosterSize = CGSize(width: 36, height: 52)"))
        XCTAssertTrue(source.contains("static let lockScreenHorizontalPadding: CGFloat = 14"))
        XCTAssertTrue(source.contains("static let lockScreenVerticalPadding: CGFloat = 8"))
        XCTAssertTrue(source.contains("static let lockScreenContentSpacing: CGFloat = 4"))
        XCTAssertTrue(view.contains("state.displayMediaInfoText"))
        XCTAssertTrue(view.contains("Text(state.displayTitle)"))
        XCTAssertTrue(view.contains("DownloadProgressBar(progress: state.progress)"))
        XCTAssertFalse(view.contains("Text(state.title)"))
        XCTAssertFalse(view.contains("Text(\"\\(Int(state.progress.rounded()))%\")"))
        XCTAssertTrue(view.contains(".background {"))
        XCTAssertFalse(view.contains("ZStack {"))
        XCTAssertTrue(view.contains(".font(.subheadline.weight(.semibold))"))
        XCTAssertFalse(view.contains("width: 44"))
        XCTAssertFalse(view.contains("height: 66"))
    }

    func testLockScreenLiveActivityBlendsPercentageIntoProgressBar() throws {
        let source = try widgetSource("NASTOOLMobileWidgets.swift")
        let progressBar = try XCTUnwrap(source.slice(from: "private struct DownloadProgressBar", to: "private struct DownloadPosterBackdrop"))

        XCTAssertTrue(progressBar.contains("Text(\"\\(Int(clampedProgress.rounded()))%\")"))
        XCTAssertTrue(progressBar.contains(".monospacedDigit()"))
        XCTAssertTrue(progressBar.contains(".foregroundStyle(.white.opacity(0.58))"))
        XCTAssertTrue(progressBar.contains(".frame(height: 12)"))
    }

    func testExpandedDynamicIslandKeepsDownloadTitleOutOfLeadingPosterRegion() throws {
        let source = try widgetSource("NASTOOLMobileWidgets.swift")
        let island = try XCTUnwrap(source.slice(from: "DynamicIsland {", to: "} compactLeading:"))
        let leadingRegion = try XCTUnwrap(island.slice(from: "DynamicIslandExpandedRegion(.leading)", to: "DynamicIslandExpandedRegion(.center)"))
        let centerRegion = try XCTUnwrap(source.slice(from: "DynamicIslandExpandedRegion(.center)", to: "} compactLeading:"))

        XCTAssertTrue(leadingRegion.contains("DownloadPosterThumbnail"))
        XCTAssertFalse(leadingRegion.contains("Text(context.state.displayTitle)"))
        XCTAssertFalse(leadingRegion.contains("context.state.displayMediaInfoText"))
        XCTAssertFalse(leadingRegion.contains("context.state.displayTransferStatusText"))
        XCTAssertTrue(centerRegion.contains("Text(context.state.displayTitle)"))
        XCTAssertTrue(centerRegion.contains(".lineLimit(1)"))
        XCTAssertTrue(centerRegion.contains(".truncationMode(.tail)"))
        XCTAssertTrue(centerRegion.contains(".layoutPriority(1)"))
        XCTAssertTrue(centerRegion.contains(".minimumScaleFactor(0.86)"))
        XCTAssertFalse(island.contains("DynamicIslandExpandedRegion(.trailing)"))
    }

    func testDownloadLiveActivitySurfacesUseSharedTransferStatusText() throws {
        let source = try widgetSource("NASTOOLMobileWidgets.swift")
        let centerRegion = try XCTUnwrap(source.slice(from: "DynamicIslandExpandedRegion(.center)", to: "} compactLeading:"))
        let lockScreenView = try XCTUnwrap(source.slice(from: "private struct DownloadLiveActivityView", to: "private struct DownloadPosterBackdrop"))

        XCTAssertTrue(centerRegion.contains("context.state.displayTransferStatusText"))
        XCTAssertTrue(lockScreenView.contains("state.displayTransferStatusText"))
        XCTAssertFalse(lockScreenView.contains("state.speedText.isEmpty ? state.state : state.speedText"))
    }

    func testExpandedDynamicIslandUsesIndependentPosterColumnAndCompactTextColumn() throws {
        let source = try widgetSource("NASTOOLMobileWidgets.swift")
        let centerRegion = try XCTUnwrap(source.slice(from: "DynamicIslandExpandedRegion(.center)", to: "} compactLeading:"))

        XCTAssertTrue(source.contains("static let dynamicIslandExpandedPosterSize = CGSize(width: 52, height: 72)"))
        XCTAssertTrue(centerRegion.contains("VStack(alignment: .leading, spacing: 4)"))
        XCTAssertTrue(centerRegion.contains("context.state.displayMediaInfoText"))
        XCTAssertTrue(centerRegion.contains("HStack(spacing: 8)"))
        XCTAssertTrue(centerRegion.contains("ProgressView(value: context.state.progress, total: 100)"))
        XCTAssertTrue(centerRegion.contains("Text(context.state.displayTransferStatusText)"))
        XCTAssertTrue(centerRegion.contains(".font(.caption2.monospacedDigit())"))
        XCTAssertFalse(source.contains("DynamicIslandExpandedRegion(.bottom)"))
        XCTAssertFalse(source.contains("DynamicIslandExpandedRegion(.trailing)"))
    }

    func testDownloadLiveActivityUsesDurablePosterSourceAcrossNASRefreshes() throws {
        let source = try widgetSource("NASTOOLMobileWidgets.swift")
        let view = try XCTUnwrap(source.slice(from: "private struct DownloadLiveActivityView", to: "private struct DownloadPosterBackdrop"))
        let contextExtension = try XCTUnwrap(source.slice(from: "private extension ActivityViewContext", to: "@main"))

        XCTAssertTrue(view.contains("attributes.posterFallbackImageData"))
        XCTAssertFalse(view.contains("state.posterImageData ?? attributes.posterFallbackImageData"))
        XCTAssertTrue(contextExtension.contains("attributes.posterFallbackImageData"))
        XCTAssertFalse(contextExtension.contains("state.posterImageData ?? attributes.posterFallbackImageData"))
    }

    func testTrackLiveActivityStartsWithNASShapedContentState() throws {
        let source = try appSource("LiveActivity/LiveActivityController.swift")
        let startOrUpdate = try XCTUnwrap(source.slice(from: "func startOrUpdate", to: "private func existingActivity"))

        XCTAssertTrue(startOrUpdate.contains("posterImageData: nil"))
        XCTAssertFalse(startOrUpdate.contains("posterImageData: posterImages.contentStateData"))
    }

    func testSearchRowsShowDownloadedCornerBadge() throws {
        let source = try appSource("Features/Search/SearchView.swift")
        let candidatesSection = try XCTUnwrap(source.slice(from: "ForEach(store.candidates)", to: "if !store.histories.isEmpty"))
        let candidateRow = try XCTUnwrap(source.slice(from: "private struct MediaCandidateRow", to: "private struct SearchResourceResultSummary"))
        let historiesSection = try XCTUnwrap(source.slice(from: "ForEach(store.histories)", to: ".swipeActions(edge: .leading"))
        let resultsSection = try XCTUnwrap(source.slice(from: "ForEach(store.results)", to: "if !store.isSearching"))

        XCTAssertTrue(source.contains("DownloadedCornerBadge"))
        XCTAssertTrue(candidatesSection.contains("isDownloaded: store.isDownloaded(candidate)"))
        XCTAssertTrue(candidateRow.contains("DownloadedCornerBadge"))
        XCTAssertTrue(historiesSection.contains("isDownloaded: store.isDownloaded(history)"))
        XCTAssertTrue(resultsSection.contains("isDownloaded: store.isDownloaded(result)"))
    }

    private func appSource(_ relativePath: String) throws -> String {
        let testDirectory = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        let appSourceURL = testDirectory
            .deletingLastPathComponent()
            .appendingPathComponent("NASTOOLMobileApp")
            .appendingPathComponent(relativePath)
        return try String(contentsOf: appSourceURL, encoding: .utf8)
    }

    private func widgetSource(_ relativePath: String) throws -> String {
        let testDirectory = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        let widgetSourceURL = testDirectory
            .deletingLastPathComponent()
            .appendingPathComponent("NASTOOLMobileWidgets")
            .appendingPathComponent(relativePath)
        return try String(contentsOf: widgetSourceURL, encoding: .utf8)
    }

    private func widgetInfoPlist() throws -> [String: Any] {
        let testDirectory = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        let infoURL = testDirectory
            .deletingLastPathComponent()
            .appendingPathComponent("NASTOOLMobileWidgets")
            .appendingPathComponent("Info.plist")
        let data = try Data(contentsOf: infoURL)
        return try XCTUnwrap(PropertyListSerialization.propertyList(from: data, format: nil) as? [String: Any])
    }
}

private extension String {
    func slice(from start: String, to end: String) -> String? {
        guard let startRange = range(of: start),
              let endRange = range(of: end, range: startRange.upperBound..<endIndex) else {
            return nil
        }
        return String(self[startRange.lowerBound..<endRange.lowerBound])
    }
}
