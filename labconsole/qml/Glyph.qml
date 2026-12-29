// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

Image {
    property string glyph
    property color ink: appearance.colors.ink
    property int side: 18
    width: side; height: side
    sourceSize: Qt.size(side*2,side*2)
    source: glyph ? "image://glyph/"+glyph+"/"+ink.toString().slice(-6) : ""
}
