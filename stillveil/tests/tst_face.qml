import QtQuick
import QtTest
import ".."

Item {
    width: 1000; height: 700
    LockFace {
        id: face
        width: 1000; height: 650
        userName: "Test user"
        onPasswordTextEdited: function(value) { passwordText = value }
    }
    SignalSpy { id: submits; target: face; signalName: "submitPassword" }
    TestCase {
        name: "StillveilFace"
        when: windowShown
        function init() {
            face.inputEnabled = false
            face.authenticatingPassword = false
            face.passwordText = ""
            face.promptVisible = false
            face.failureMessage = ""
            face.width = 1000; face.height = 650
            submits.clear()
        }
        function test_preview_cannot_submit() {
            face.passwordText = "synthetic"
            face.attempt()
            face.reveal("x")
            compare(submits.count, 0)
            compare(face.promptVisible, false)
        }
        function test_empty_password_not_submitted() {
            face.inputEnabled = true
            face.attempt()
            compare(submits.count, 0)
        }
        function test_typing_reveals_and_preserves_first_character() {
            face.inputEnabled = true
            face.forceActiveFocus()
            tryCompare(face, "activeFocus", true)
            keyClick("a")
            tryCompare(face, "promptVisible", true)
            compare(face.passwordText, "a")
        }
        function test_enter_submits_text_field_value() {
            face.inputEnabled = true
            face.reveal("")
            var entry = findChild(face, "passwordEntry")
            tryCompare(entry, "activeFocus", true)
            keyClick("a")
            keyClick("b")
            keyClick(Qt.Key_Return)
            compare(submits.count, 1)
            compare(submits.signalArguments[0][0], "ab")
        }
        function test_submit_and_busy_guard() {
            face.inputEnabled = true
            face.passwordText = "synthetic"
            face.attempt()
            compare(submits.count, 1)
            face.authenticatingPassword = true
            face.attempt()
            compare(submits.count, 1)
        }
        function test_cancel_clears_entry() {
            face.inputEnabled = true
            face.reveal("synthetic")
            face.cancelEntry()
            compare(face.passwordText, "")
            compare(face.promptVisible, false)
        }
        function test_disable_clears_entry() {
            face.inputEnabled = true
            face.reveal("synthetic")
            face.inputEnabled = false
            compare(face.passwordText, "")
            compare(face.promptVisible, false)
        }
        function test_password_masked_and_preview_disabled() {
            var entry = findChild(face, "passwordEntry")
            compare(entry.echoMode, TextInput.Password)
            compare(entry.passwordMaskDelay, 0)
            compare(entry.enabled, false)
        }
        function test_small_screen_card_stays_inside() {
            face.width = 320; face.height = 300
            face.promptVisible = true
            var card = findChild(face, "passwordCard")
            var top = card.mapToItem(face, 0, 0)
            var bottom = card.mapToItem(face, card.width, card.height)
            verify(top.x >= 0 && top.y >= 0)
            verify(bottom.x <= face.width && bottom.y <= face.height)
        }
        function test_url_escapes_special_characters() {
            compare(face.fileUrl('/tmp/a #?.png'), 'file:///tmp/a%20%23%3F.png')
        }
    }
}
