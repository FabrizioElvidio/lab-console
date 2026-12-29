// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

C.TextField {
    id: f
    readonly property var t: appearance.colors
    property bool search: false
    property string label: placeholderText
    implicitHeight: 40
    implicitWidth: 180
    leftPadding: search ? 39 : 12; rightPadding: search && length ? 35 : 12
    verticalAlignment: TextInput.AlignVCenter
    font.pixelSize: 14
    Accessible.name: label
    color: t.ink; placeholderTextColor: t.soft
    selectionColor: t.accent; selectedTextColor: t.onAccent
    selectByMouse: true
    background: Rectangle {
        radius: 8; color: f.t.panel
        border.width: f.activeFocus ? 2 : 1
        border.color: f.activeFocus ? f.t.accent : f.t.line
        Glyph { visible: f.search; x: 12; anchors.verticalCenter: parent.verticalCenter; ink: f.t.soft; glyph: "search" }
    }
    Btn {
        visible: f.search && !!f.length; tip: "Clear search"
        anchors.right: parent.right; anchors.rightMargin: 5; anchors.verticalCenter: parent.verticalCenter
        width: 28; height: 28; plain: true; glyph: "close"
        onClicked: { f.clear(); f.forceActiveFocus() }
    }
}
