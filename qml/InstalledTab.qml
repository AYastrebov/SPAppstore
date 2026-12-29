// SPAppstore - the apps the Store has installed.
import QtQuick 2.0
import "Material.js" as M

SwipeList {
    id: tabList
    signal versionsAsked(var item)
    rows: store.installed
    delegate: Rectangle {
        id: row
        property bool auto: store.st && parseInt(store.st.autostart) === parseInt(modelData.id)      // it is the one that starts with the car
        property bool leaves: store.removing !== "" && parseInt(store.removing) === parseInt(modelData.id)       // it is being removed
        x: tabList.rowX; width: tabList.width; height: 180 * u; radius: 24 * u; color: M.card; clip: true
        Rectangle { anchors.fill: parent; radius: parent.radius; color: M.primary; opacity: touch.pressed ? 0.08 : 0
                    Behavior on opacity { NumberAnimation { duration: 140 } } }
        MouseArea { id: touch; property string label: "Details of " + modelData.name; anchors.fill: parent; onClicked: store.openPageFrom(modelData.id, modelData.name, row, face) }
        LetterIcon { id: face; u: store.u; opacity: store.flying === "" + modelData.id ? 0 : 1; x: 20 * u; y: 16 * u; picture: store.pictureOf(modelData); name: modelData.name; appId: modelData.id }
        Text { id: title; x: 106 * u; y: 12 * u; width: Math.min(implicitWidth, parent.width - 138 * u - versionChip.width); elide: Text.ElideRight
               textFormat: Text.PlainText; text: modelData.name; color: M.text; font.pixelSize: 29 * u; font.bold: true }
        VersionChip { id: versionChip; u: store.u; x: title.x + title.width + 12 * u; anchors.verticalCenter: title.verticalCenter; version: modelData.version }
        Text { x: 106 * u; y: 56 * u; width: parent.width - 126 * u; elide: Text.ElideMiddle
               text: modelData.id + "  |  " + (modelData.repoLabel ? modelData.repoLabel : modelData.repo); color: M.text2; font.pixelSize: 20 * u }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 18 * u; y: 96 * u; spacing: 10 * u
            StoreButton {                         // not offered any more: only there to switch it off where it is on
                u: store.u
                visible: row.auto
                width: 230 * u; height: 72 * u; textSize: 24; kind: "filled"
                label: "Starts with car"
                active: store.online
                onClicked: store.act("/api/autostart?id=0")
            }
            StoreButton {                         // only where there is something to choose
                u: store.u
                visible: store.versionsOf(modelData) !== null
                width: 72 * u; height: 72 * u; kind: "tonal"
                label: "Versions"; icon: "icon-versions.png"
                active: !store.busy
                onClicked: tabList.versionsAsked(modelData)
            }
            StoreButton {
                u: store.u
                visible: !row.leaves
                width: 72 * u; height: 72 * u; kind: "red"
                label: "Uninstall"; icon: "icon-remove.png"
                active: store.canRemove && store.removing === ""
                onClicked: store.uninstall(modelData)
            }
            ProgressRing { u: store.u; visible: row.leaves; width: 72 * u; height: 72 * u; label: "Uninstalling"; picture: "icon-remove.png" }
        }
    }
    Text {
        visible: store.online && store.installed.length === 0
        x: tabList.rowX; width: tabList.width; wrapMode: Text.WordWrap; color: M.text2; font.pixelSize: 26 * u
        text: "Nothing installed by the Store yet. Apps that came with the unit are not listed here and are never changed."
    }
}
