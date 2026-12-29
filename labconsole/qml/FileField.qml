// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import QtQuick.Dialogs as D
RowLayout {
    id: box
    property alias path: field.text
    property string label
    property bool folder: false
    onActiveFocusChanged:if(activeFocus && !field.activeFocus && !choose.activeFocus) field.forceActiveFocus()
    Field { id:field; label:box.label; placeholderText:box.folder?"Choose folder…":"Choose file…"; Layout.fillWidth:true }
    Btn { id:choose; glyph:"folder"; text:"Browse"; onClicked:box.folder?dirs.open():files.open() }
    D.FileDialog { id:files; title:box.label; onAccepted:box.path=bridge.filename(selectedFile) }
    D.FolderDialog { id:dirs; title:box.label; onAccepted:box.path=bridge.filename(selectedFolder) }
}
