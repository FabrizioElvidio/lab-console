// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var shell
    readonly property var t: shell.t
    readonly property var s: shell.s
    readonly property bool grid: t.grid
    readonly property var base: s.cards.filter(c=>!shell.groupFilter || c.group===shell.groupFilter)
    readonly property var items: base.filter(c=> {
        const q=shell.query.trim().toLowerCase()
        return [c.label,c.kind,c.group,c.last,c.route].join(" ").toLowerCase().includes(q) &&
            (shell.filter==="All" || (shell.filter==="Starred" && c.starred) ||
             (shell.filter==="Disabled" && !c.active) ||
             (shell.filter==="Needs review" && ["bad","warn"].includes(c.tone)))
    })
    readonly property bool narrow: width<865
    readonly property bool filtered: !!shell.groupFilter || !!shell.query.trim() || shell.filter!=="All"
    readonly property var targets: items.filter(c=>c.active).map(c=>c.uid)
    readonly property int issues: base.filter(c=>["warn","bad"].includes(c.tone)).length
    spacing:0
    function change(cmd, args) {
        const y=table.contentY
        if(shell.cmd(cmd,args)) {
            table.forceLayout()
            table.contentY=Math.max(0,Math.min(y,table.contentHeight-table.height))
        }
    }
    Connections {
        target:shell
        function onSearchRequested(){ search.forceActiveFocus(); search.selectAll() }
        function onRefreshServices(){
            if(view.targets.length) shell.cmd("refresh",{keys:view.targets})
        }
    }
    RowLayout {
        Layout.fillWidth:true; spacing:10
        ColumnLayout {
            spacing:4; Layout.fillWidth:true
            Ink { text:shell.groupFilter || "Services"; px:28; font.letterSpacing:-.6; strong:true; Layout.fillWidth:true }
            Ink {
                text:view.base.length+(view.base.length===1?" connection":" connections")+
                    (view.issues?"   ·   "+view.issues+" to review":"")+(shell.demo?"   ·   Sample data":"")
                color:view.t.muted; Layout.fillWidth:true
            }
        }
        Btn { objectName:"refreshServices"; text:s.busy?"Refreshing…":view.filtered?"Refresh shown":"Refresh all"
            glyph:"refresh"; enabled:!s.busy && !!view.targets.length
            tip:"Read one view for each enabled service in this list   F5"; onClicked:shell.refresh() }
        Btn { text:"Add service"; glyph:"add"; objectName:"add"; primary:true; enabled:!s.busy; tip:"Add service   Ctrl+N"; onClicked:shell.add() }
    }
    RowLayout {
        Layout.fillWidth:true; Layout.topMargin:25; spacing:10
        Field { id:search; objectName:"serviceSearch"; Layout.fillWidth:true; search:true; placeholderText:"Search services, types or groups"; text:shell.query
            onTextChanged:if(shell.query!==text) shell.query=text
            onAccepted: if(view.items.length===1 && view.items[0].active) shell.select(view.items[0].uid) }
        Pick {
            visible:view.narrow && !!s.groups.length; Layout.preferredWidth:156; model:["All groups"].concat(s.groups)
            currentIndex:Math.max(0,model.indexOf(shell.groupFilter))
            onActivated:i=>shell.groupFilter=i?model[i]:""
        }
        Rectangle {
            implicitWidth:84; implicitHeight:40; radius:9; color:view.t.panel; border.color:view.t.line
            Row { anchors.centerIn:parent
                Btn { objectName:"list"; plain:true; width:38; height:32; selected:!view.grid; glyph:"list"; tip:"List view"; onClicked:appearance.layout(false) }
                Btn { objectName:"grid"; plain:true; width:38; height:32; selected:view.grid; glyph:"grid"; tip:"Grid view"; onClicked:appearance.layout(true) }
            }
        }
    }
    RowLayout {
        Layout.fillWidth:true; Layout.topMargin:14; Layout.bottomMargin:17; spacing:5
        Repeater {
            model:["All","Starred","Needs review","Disabled"]
            Btn {
                required property string modelData
                objectName:"show-"+modelData; text:modelData; selected:shell.filter===modelData
                glyph:modelData==="Starred"?"star":""; iconSize:15
                px:13; plain:true; Layout.preferredHeight:33
                onClicked:shell.filter=modelData
            }
        }
        Item { Layout.fillWidth:true }
        Ink { text:view.items.length+" of "+view.base.length; color:view.t.soft; px:13 }
    }
    Rectangle {
        Layout.fillWidth:true; Layout.fillHeight:true; Layout.minimumHeight:0
        radius:13; color:view.grid && view.items.length ? "transparent" : view.t.panel
        border.color:view.grid && view.items.length?"transparent":view.t.line
        ColumnLayout {
            anchors.centerIn:parent; visible:!view.items.length; spacing:14
            Mark { record:({icon:s.cards.length?"search":"layers",tint:3}); side:54; Layout.alignment:Qt.AlignHCenter }
            Ink { text:s.cards.length?"No services match":"Add your first service"; strong:true; px:20; Layout.alignment:Qt.AlignHCenter }
            Ink { text:s.cards.length?"Try a different search or filter.":"Choose a plugin and save a connection in your vault."; color:view.t.muted }
            Btn { text:s.cards.length?"Clear filters":"Browse services"; Layout.alignment:Qt.AlignHCenter
                  onClicked:s.cards.length?shell.services(""):shell.add() }
        }
        ColumnLayout {
            anchors.fill:parent; anchors.margins:view.grid?0:1; spacing:0; visible:!!view.items.length
            Item {
                visible:!view.grid; Layout.fillWidth:true; Layout.preferredHeight:42
                Ink { text:"Service"; x:20; height:parent.height; strong:true; px:13; color:view.t.soft }
                Ink { text:"Group"; x:Math.floor(parent.width*.32); height:parent.height; strong:true; px:13; color:view.t.soft; visible:!view.narrow }
                Ink { text:"Last view"; x:Math.floor(parent.width*(view.narrow?.39:.49)); height:parent.height; strong:true; px:13; color:view.t.soft }
                Ink { text:"Status"; x:parent.width-216; height:parent.height; strong:true; px:13; color:view.t.soft }
                Rectangle { anchors.bottom:parent.bottom; width:parent.width; height:1; color:view.t.subtle }
            }
            GridView {
                id: table; objectName:"connections"
                cacheBuffer:0
                Layout.fillWidth:true; Layout.fillHeight:true; Layout.minimumHeight:0
                clip:true; boundsBehavior:Flickable.StopAtBounds; keyNavigationEnabled:true
                property int cols: view.grid ? Math.max(2,Math.floor(width/298)) : 1
                cellWidth:Math.floor(width/cols); cellHeight:view.grid?173:72
                model:view.items
                C.ScrollBar.vertical:C.ScrollBar {}
                delegate: C.AbstractButton {
                    id: entry
                    required property var modelData
                    required property int index
                    property var c: modelData
                    property int endX: width-216
                    property int secondX: Math.floor(width*(view.narrow?.39:.49))
                    width:table.cellWidth-(view.grid?10:0); height:table.cellHeight-(view.grid?12:0)
                    objectName:"card-"+c.uid; hoverEnabled:true
                    Accessible.name:c.label+", "+c.kind+", "+c.status
                    onClicked: {
                        if(c.pluginOff) shell.plugins(c.kind)
                        else if(!c.enabled) menu.open()
                        else shell.select(c.uid)
                    }
                    background: Rectangle {
                        radius:view.grid?12:7
                        color:entry.hovered?view.t.hover:view.t.panel
                        border.color:entry.visualFocus?view.t.accent:view.grid?view.t.line:"transparent"
                        Rectangle { visible:!view.grid && entry.index<view.items.length-1; height:1; width:parent.width-32; x:16; anchors.bottom:parent.bottom; color:view.t.subtle }
                    }
                    contentItem: Item {
                        Mark { record:entry.c; x:18; y:16; opacity:entry.c.active?1:.54 }
                        Column {
                            x:70; y:16; spacing:3; width: view.grid?parent.width-162:(view.narrow?entry.secondX:Math.floor(parent.width*.32))-85
                            Ink { text:entry.c.label; width:parent.width; px:15; strong:true }
                            Ink { text:entry.c.kind; width:parent.width; px:13; color:view.t.muted }
                        }
                        Ink {
                            visible:!view.grid&&!view.narrow; x:Math.floor(parent.width*.32); height:parent.height
                            width:Math.max(0,entry.secondX-x-12); text:entry.c.group||"—"; color:view.t.muted
                        }
                        Column {
                            x:view.grid?18:entry.secondX; y:view.grid?73:16; spacing:4
                            width:view.grid?parent.width-34:Math.max(0,entry.endX-x-12)
                            Ink { text:view.grid?entry.c.group||"Ungrouped":entry.c.last||"—"; width:parent.width; px:14 }
                            Ink { text:entry.c.route; width:parent.width; px:12; color:view.t.soft }
                        }
                        Badge { label:entry.c.status; tone:entry.c.tone; x:view.grid?18:entry.endX; y:view.grid?122:23 }
                        Ink { visible:view.grid; text:entry.c.last; color:view.t.muted; px:12; y:126; x:133; width:Math.max(0,parent.width-x-18); horizontalAlignment:Text.AlignRight }
                        Btn {
                            objectName:"star-"+entry.c.uid; glyph:entry.c.starred?"favorite":"star"; plain:true; iconSize:17
                            tint:entry.c.starred?view.t.amber:view.t.soft; tip:entry.c.starred?"Unstar":"Star service"
                            x:parent.width-84; y:15; enabled:!s.busy
                            onClicked:view.change("star",{key:entry.c.uid,starred:!entry.c.starred})
                        }
                        Btn { objectName:"more-"+entry.c.uid; x:parent.width-47; y:15; plain:true; glyph:"dots"; tip:"Service options"; onClicked:menu.open()
                            C.Popup {
                                id:menu; x:parent.width-width; y:parent.height; width:215; padding:6; focus:true; margins:10
                                background:Rectangle { color:view.t.panel; radius:10; border.color:view.t.line }
                                contentItem:Column {
                                    Btn { width:parent.width; text:entry.c.pluginOff?"Enable in Plugins":entry.c.enabled?"Disable service":"Enable service"
                                        objectName:"power-"+entry.c.uid; glyph:"power"; plain:true; alignStart:true; enabled:!s.busy
                                        onClicked:{ menu.close(); if(entry.c.pluginOff)shell.plugins(entry.c.kind)
                                             else view.change("power",{key:entry.c.uid,enabled:!entry.c.enabled}) } }
                                    Btn { width:parent.width; text:"Manage plugin"; glyph:"puzzle"; plain:true; alignStart:true; onClicked:{menu.close();shell.plugins(entry.c.kind)} }
                                    Btn { width:parent.width; text:"Edit service"; glyph:"edit"; plain:true; alignStart:true; visible:!shell.demo; enabled:!s.busy&&!entry.c.pluginOff
                                        objectName:"edit-"+entry.c.uid; onClicked:{menu.close();shell.edit(entry.c)} }
                                    Btn { width:parent.width; text:"Remove service"; danger:true; glyph:"trash"; plain:true; alignStart:true; visible:!shell.demo; enabled:!s.busy
                                        objectName:"remove-"+entry.c.uid; onClicked:{menu.close();shell.remove(entry.c)} }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    Ink { Layout.topMargin:11; text:shell.demo?"Offline demo. Changes reset on exit.":"Status reflects the last view read. Open a service to inspect it."; color:view.t.soft; px:12 }
}
