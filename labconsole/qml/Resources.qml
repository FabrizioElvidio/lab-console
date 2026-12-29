// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var shell
    readonly property var t: shell.t
    readonly property var s: shell.s
    readonly property bool activity: s.page==="activity"
    readonly property var card: s.current
    readonly property var matches: s.rows.length>0 ? bridge.search(search.text,attention.checked?"attention":"") : []
    readonly property int index: list.currentIndex>=0 && list.currentIndex<matches.length ? matches[list.currentIndex] : -1
    readonly property var current: index<0 ? ({}) : s.rows[index]||({})
    readonly property var fields: current.name!==undefined && index>=0 ? bridge.detailFields(index) : []
    readonly property bool structured: fields.length>0 && !raw.checked
    spacing:16
    Connections {
        target:bridge
        function onViewChanged(){ search.clear(); attention.checked=false; list.currentIndex=0 }
    }
    Connections { target:shell; function onSearchRequested(){ search.forceActiveFocus();search.selectAll() } }
    RowLayout {
        Layout.fillWidth:true; spacing:13
        Btn { visible:!view.activity; objectName:"back"; glyph:"back"; tip:"Back to services"; plain:true; onClicked:shell.back() }
        Mark { visible:!view.activity; record:view.card; side:46 }
        ColumnLayout {
            spacing:4; Layout.fillWidth:true
            Ink { text:view.activity?"Activity":view.card.label||""; px:26; font.letterSpacing:-.6; strong:true; Layout.fillWidth:true }
            Ink { text:view.activity?"Recent events in this session. Locking clears this history.":
                (view.card.kind||"")+"   ·   "+(view.card.route||"")+(view.card.writes?"   ·   Actions enabled":"   ·   Read only")
                color:view.t.muted; Layout.fillWidth:true; px:13 }
        }
        Btn { visible:!view.activity && !shell.demo; plain:true; glyph:"edit"; tip:"Edit service"; enabled:!s.busy; onClicked:shell.edit(view.card) }
        Btn { visible:!view.activity; glyph:"refresh"; text:s.working?"Reading…":"Refresh"; enabled:!s.busy; onClicked:shell.refresh() }
    }
    RowLayout {
        Layout.fillWidth:true; spacing:10
        Pick { id:sets; objectName:"viewPicker"; visible:!view.activity; Layout.preferredWidth:Math.min(295,view.width*.32)
            model:s.views; currentIndex:Math.max(0,model.indexOf(s.view)); Accessible.name:"Service view"
            onActivated:i=>shell.cmd("select",{key:view.card.uid,view:model[i]}) }
        Field { id:search; objectName:"filter"; Layout.fillWidth:true; search:true; placeholderText:view.activity?"Search events":"Search names and details" }
        Btn { id:attention; objectName:"attention"; text:"Needs review"; selected:checked; checkable:true; px:13 }
    }
    Rectangle {
        Layout.fillWidth:true; Layout.fillHeight:true; Layout.minimumHeight:0
        color:view.t.panel; radius:12; border.color:view.t.line
        ColumnLayout {
            visible:!view.matches.length; anchors.centerIn:parent; width:parent.width-60; spacing:14
            Mark { record:({icon:s.readError?"info":s.working?"refresh":"search",tint:s.readError?5:3}); side:48; Layout.alignment:Qt.AlignHCenter }
            Ink { text:s.readError?"Could not read service":s.working?"Reading…":s.rows.length?"No matches":"No items"; strong:true; px:20; Layout.alignment:Qt.AlignHCenter }
            Ink { text:s.readError||""; visible:!!text; wrapMode:Text.Wrap; color:view.t.red; Layout.fillWidth:true; horizontalAlignment:Text.AlignHCenter }
            Btn { visible:s.rows.length>0; text:"Clear filters"; onClicked:{search.clear();attention.checked=false} Layout.alignment:Qt.AlignHCenter }
        }
        RowLayout {
            visible:!!view.matches.length; anchors.fill:parent; anchors.margins:1; spacing:0
            ListView {
                id:list; objectName:"rows"; Layout.preferredWidth:Math.max(298,view.width*.40); Layout.fillHeight:true; Layout.margins:8
                cacheBuffer:0
                clip:true; boundsBehavior:Flickable.StopAtBounds; keyNavigationEnabled:true
                model:view.matches
                onModelChanged:currentIndex=model.length?0:-1
                C.ScrollBar.vertical:C.ScrollBar {}
                delegate:C.AbstractButton {
                    id:row
                    required property int index
                    required property int modelData
                    property var item:s.rows[modelData]||({})
                    width:list.width-6; height:72; hoverEnabled:true
                    Accessible.name:(item.name||"")+"   "+(item.status||"")
                    onClicked:list.currentIndex=index
                    background:Rectangle { radius:8; color:list.currentIndex===row.index ? view.t.active : row.hovered?view.t.hover:"transparent"
                        border.color:row.visualFocus?view.t.accent:"transparent" }
                    contentItem:ColumnLayout {
                        spacing:3
                        RowLayout {
                            Layout.fillWidth:true; Layout.leftMargin:14; Layout.rightMargin:12; Layout.topMargin:10; spacing:8
                            Ink { text:row.item.name||""; Layout.fillWidth:true; strong:true }
                            Badge { label:row.item.status||""; tone:row.item.tone||""; visible:!!label; Layout.maximumWidth:row.width*.43 }
                        }
                        Ink { text:row.item.note||row.item.kind||""; color:view.t.muted; px:13; Layout.fillWidth:true
                            Layout.leftMargin:14; Layout.rightMargin:10; Layout.bottomMargin:11 }
                    }
                }
            }
            Rectangle { Layout.fillHeight:true; width:1; color:view.t.line }
            ColumnLayout {
                Layout.fillWidth:true; Layout.minimumWidth:0; Layout.fillHeight:true; Layout.margins:21; spacing:12
                RowLayout {
                    Layout.fillWidth:true
                    Ink { text:view.current.kind||""; px:13; color:view.t.accent; strong:true; Layout.fillWidth:true }
                    Btn { id:raw; objectName:"format"; visible:view.fields.length>0; checkable:true; plain:true; glyph:checked?"list":"code"
                          text:checked?"Fields":"Text"; px:13; Layout.preferredHeight:30 }
                }
                Ink { text:view.current.name||""; px:20; strong:true; Layout.fillWidth:true; wrapMode:Text.Wrap; maximumLineCount:3 }
                Rectangle { height:1; Layout.fillWidth:true; color:view.t.subtle }
                ListView {
                    visible:view.structured; Layout.fillWidth:true; Layout.fillHeight:true; Layout.minimumHeight:0
                    clip:true; model:view.fields; boundsBehavior:Flickable.StopAtBounds
                    C.ScrollBar.vertical:C.ScrollBar {}
                    delegate: Item {
                        id:pair
                        required property var modelData
                        width:ListView.view.width-10; height:Math.max(key.implicitHeight,value.implicitHeight)+25
                        Ink {
                            id:key; text:pair.modelData.title; color:view.t.muted; px:13; y:11
                            width:parent.width*.39; wrapMode:Text.Wrap
                            HoverHandler {id: hover}
                            C.ToolTip.delay:550
                            C.ToolTip.visible:hover.hovered && pair.modelData.title!==pair.modelData.path
                            C.ToolTip.text:pair.modelData.path
                        }
                        C.TextArea {
                            id:value; readOnly:true; selectByMouse:true; background:null; padding:0
                            x:key.width+10; width:parent.width-x; y:10
                            text:pair.modelData.value; textFormat:TextEdit.PlainText
                            color:view.t.ink; font.pixelSize:14; wrapMode:TextEdit.Wrap
                        }
                        Rectangle { width:parent.width; height:1; color:view.t.subtle; anchors.bottom:parent.bottom }
                    }
                }
                C.ScrollView {
                    visible:!view.structured
                    id:scroller; Layout.fillWidth:true; Layout.fillHeight:true; Layout.minimumHeight:0; contentWidth:availableWidth; clip:true
                    C.ScrollBar.horizontal.policy:C.ScrollBar.AlwaysOff
                    C.TextArea {
                        objectName:"details"
                        text: view.current.name!==undefined && view.index>=0 ? bridge.details(view.index) || view.current.note || view.current.status || "" : ""
                        textFormat:TextEdit.PlainText; readOnly:true; selectByMouse:true; color:view.t.ink
                        font.pixelSize:14; wrapMode:TextEdit.Wrap; padding:2; rightPadding:13; background:null
                        onTextChanged: {cursorPosition=0; if(scroller.contentItem)scroller.contentItem.contentY=0}
                    }
                }
                Flow {
                    id: actions; Layout.fillWidth:true; spacing:7; visible:!!children.length
                    Repeater {
                        model:view.current.actions||[]
                        Btn {
                            required property string modelData
                            text:modelData; enabled:!s.busy
                            onClicked:shell.cmd("plan",{index:view.index,action:modelData})
                        }
                    }
                }
            }
        }
    }
    RowLayout {
        Layout.fillWidth:true
        Ink { text:view.matches.length+" of "+s.rows.length+(view.activity?" events":" items"); color:view.t.soft; px:12 }
        Item { Layout.fillWidth:true }
        Ink { text:!s.stamp?"":shell.demo?"Offline sample":"Last read   "+s.stamp; color:view.t.soft; px:12 }
    }
}
