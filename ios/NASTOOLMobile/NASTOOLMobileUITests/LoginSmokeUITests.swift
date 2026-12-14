import XCTest

@MainActor
final class LoginSmokeUITests: XCTestCase {
    func testFreshLaunchShowsLoginControls() {
        let app = XCUIApplication()
        app.launchEnvironment["NASTOOL_UI_TESTING"] = "1"
        app.launch()

        XCTAssertTrue(app.textFields["Server URL"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.buttons["Row 9"].exists)
        XCTAssertTrue(app.textFields["Username"].exists)
        XCTAssertTrue(app.secureTextFields["Password"].exists)
        XCTAssertTrue(app.buttons["Sign In"].exists)
    }

    func testProjectionistTicketReturnsToLogin() {
        let app = XCUIApplication()
        app.launchEnvironment["NASTOOL_UI_TESTING"] = "1"
        app.launch()

        let ticket = app.buttons["Row9.Ticket"]
        XCTAssertTrue(ticket.waitForExistence(timeout: 5))
        ticket.tap()
        XCTAssertTrue(app.staticTexts["放映员 99"].waitForExistence(timeout: 3))
        app.buttons["关闭"].tap()
        XCTAssertTrue(app.textFields["Server URL"].waitForExistence(timeout: 3))
        XCTAssertFalse(app.buttons["Sign In"].isEnabled)
    }

    func testPasswordVisibilityKeepsTheLoginForm() {
        let app = XCUIApplication()
        app.launchEnvironment["NASTOOL_UI_TESTING"] = "1"
        app.launch()

        let secure = app.secureTextFields["Password"]
        XCTAssertTrue(secure.waitForExistence(timeout: 5))
        secure.tap()
        secure.typeText("example")
        app.buttons["显示密码"].tap()
        let visible = app.textFields["Password"]
        XCTAssertTrue(visible.waitForExistence(timeout: 3))
        XCTAssertEqual(visible.value as? String, "example")
        app.buttons["隐藏密码"].tap()
        XCTAssertTrue(secure.waitForExistence(timeout: 3))
        XCTAssertFalse(visible.exists)
    }
}
