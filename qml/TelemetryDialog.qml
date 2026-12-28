// SPAppstore - "Share hardware info?": asked once, and again from the settings. It shows the very text that is sent
// (core/store/telemetry.c). Nothing is sent before the user presses Share.
import QtQuick 2.0
import "Material.js" as M

Rectangle {
    id: share
    objectName: "telemetryPage"
    property var store                            // Store.qml: the state, and what can be asked of it
    property real u: store.u
    property var t: store.telemetry
    property bool open: false                     // the report itself is shown, not what it is about
    property bool asking: true                    // the question; else it was opened from the settings only to look

    visible: false
    color: M.scrim
    function ask() { asking = true; open = false; show() }
    function look() { asking = false; open = true; show() }
    function show() { flick.contentY = 0; visible = true; store.request("POST", "/api/telemetry/look", function (r) { store.poll() }) }
    function answer(on) { visible = false; store.act("/api/telemetry?on=" + (on ? "1" : "0")) }

    // the report as lines that can be read; it is the same text, only spread out
    function lines(report) {
        if (report === "") return "Reading..."
        try { return JSON.stringify(JSON.parse(report), null, 2) } catch (e) { return report }
    }

    MouseArea { anchors.fill: parent }            // a touch beside the box is no answer
    Rectangle {
        anchors.centerIn: parent; width: parent.width - 80 * u; radius: 28 * u; color: M.dialog
        height: Math.min(parent.height - 24 * u, flick.y + body.height + 20 * u + buttons.height + 24 * u)
        Text {
            id: title
            x: 32 * u; y: (store.widget ? 14 : 28) * u; width: parent.width - 64 * u; wrapMode: Text.WordWrap
            text: share.open ? "What is sent" : "Share hardware info?"; color: M.text; font.pixelSize: 34 * u
        }
        Rectangle {                               // there is more than fits
            visible: flick.contentHeight > flick.height + 1
            anchors.right: parent.right; anchors.rightMargin: 10 * u; width: 6 * u; radius: 3 * u; color: M.line
            height: flick.height * flick.height / Math.max(1, flick.contentHeight)
            y: flick.y + (flick.height - height) * Math.max(0, Math.min(1, flick.contentY / Math.max(1, flick.contentHeight - flick.height)))
        }
        Flickable {
            id: flick
            anchors.top: title.bottom; anchors.topMargin: (store.widget ? 8 : 16) * u; anchors.bottom: buttons.top; anchors.bottomMargin: 20 * u
            x: 32 * u; width: parent.width - 64 * u; clip: true
            contentWidth: width; contentHeight: body.height; boundsBehavior: Flickable.StopAtBounds
            Text {
                id: body
                objectName: "telemetryText"
                width: parent.width; wrapMode: Text.Wrap; textFormat: Text.PlainText; color: M.text2; font.pixelSize: (share.open ? 22 : 24) * u
                text: share.open ? share.lines(share.t ? share.t.report : "")
                    : "It helps to make Homebrew and its apps work on more cars. Sent once for each version of Homebrew:\n\n"
                      + "- the IHU version, its processor, graphics, memory and storage\n"
                      + "- the car's model, model year, engine, gearbox and a few parts, such as the amplifier\n\n"
                      + "Never sent: the VIN, serial numbers, your location, names, or which apps you have. The model year is worked out in the car from the VIN.\n\n"
                      + "You can change this in the settings at any time."
                      + (share.t && share.t.preview ? "\n\nThis test version sends nothing yet. You can see what it would send." : "")
            }
        }
        Item {
            id: buttons
            x: 24 * u; width: parent.width - 48 * u; height: 72 * u
            anchors.bottom: parent.bottom; anchors.bottomMargin: 24 * u
            StoreButton {
                u: share.u
                visible: share.asking
                width: 250 * u; height: 72 * u; kind: "text"
                label: share.open ? "Back" : "See what is sent"
                onClicked: { share.open = !share.open; flick.contentY = 0 }
            }
            StoreButton {
                u: share.u
                visible: share.asking
                anchors.right: yes.left; anchors.rightMargin: 12 * u; width: 170 * u; height: 72 * u; kind: "text"
                label: "No thanks"
                onClicked: share.answer(false)
            }
            StoreButton {
                id: yes
                u: share.u
                anchors.right: parent.right; width: 150 * u; height: 72 * u; kind: share.asking ? "filled" : "text"
                label: share.asking ? "Share" : "Close"
                onClicked: { if (share.asking) share.answer(true); else share.visible = false }
            }
        }
    }
}
