// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

C.ComboBox {
    id: pick
    readonly property var t: appearance.colors
    implicitWidth: 190; implicitHeight: 40
    padding: 12; topPadding: 0; bottomPadding: 0; rightPadding: 36
    background: Rectangle { radius: 8; color: pick.t.panel; border.color: pick.activeFocus ? pick.t.accent : pick.t.line }
    contentItem: Ink { text: pick.displayText }
    indicator: Glyph { x: pick.width-30; anchors.verticalCenter: parent.verticalCenter; glyph: "down"; side: 15; ink: pick.t.muted }
    delegate: C.ItemDelegate {
        required property int index
        required property string modelData
        width: pick.width-10; height: 36
        highlighted: pick.highlightedIndex===index
        background: Rectangle { radius: 5; color: parent.highlighted ? pick.t.active : "transparent" }
        contentItem: Ink { text: parent.modelData; color: parent.highlighted ? pick.t.accent : pick.t.ink }
    }
    popup: C.Popup {
        y: pick.height+3; width: pick.width
        topMargin: 10; bottomMargin: 10; padding: 5
        implicitHeight: Math.min(285,contentItem.implicitHeight+10)
        background: Rectangle { radius: 9; color: pick.t.panel; border.color: pick.t.line }
        contentItem: ListView {
            clip: true; implicitHeight: contentHeight
            model: pick.popup.visible ? pick.delegateModel : null
            currentIndex: pick.highlightedIndex
            C.ScrollBar.vertical: C.ScrollBar {}
        }
    }
}
