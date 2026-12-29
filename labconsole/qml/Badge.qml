// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

Rectangle {
    property string label
    property string tone
    readonly property var t: appearance.colors
    readonly property color ink: tone==="good"?t.green:tone==="bad"?t.red:tone==="warn"?t.amber:t.muted
    implicitHeight: 25; implicitWidth: caption.implicitWidth+29
    radius: 13; color: Qt.alpha(ink,.105)
    Rectangle { width: 6; height: 6; radius: 3; color: parent.ink; x: 9; anchors.verticalCenter: parent.verticalCenter }
    Ink { id: caption; text: parent.label; x: 20; width: Math.max(0,parent.width-29); anchors.verticalCenter: parent.verticalCenter; color: parent.ink; px: 12; strong: true }
}
