# -*- coding: utf-8 -*-
"""Run in a blank Rhino 8 document using ScriptEditor (Python 3).
Keep the controller focused for keyboard input. Close it to restore the view."""
import math
import time

import Eto.Drawing as ed
import Eto.Forms as ef
import Rhino
import scriptcontext
from Rhino.Geometry import BoundingBox, Line, Point2d, Point3d, Transform, Vector3d
from System import Action, Array
from System.Drawing import Color, Point, Rectangle

SESSION_KEY = "RhinoExhibitMaze"
WALLS = [
    ("West wall", -0.2, 0, 0, 9),
    ("East wall", 6, 0, 6.2, 9),
    ("South wall", 0, -0.2, 6, 0),
    ("North wall", 0, 9, 6, 9.2),
    ("Divider", 0, 4.4, 4.1, 4.6),
]
EXIT = (4.4, 8.6, 5.7, 8.95)
SWITCH = (3.65, 3.4, 4.05, 3.75)

INK = Color.FromArgb(28, 29, 31)
HATCH = Color.FromArgb(96, 98, 103)
YELLOW = Color.FromArgb(255, 221, 31)
PAPER = Color.FromArgb(249, 247, 241)
HINGE = (4.2, 4.5)

def face_hatch(origin, horizontal, vertical, width, height, spacing):
    lines = []
    for index in range(math.floor(-height / spacing), math.ceil(width / spacing) + 1):
        offset = index * spacing
        low = max(0, -offset)
        high = min(height, width - offset)
        if high - low > spacing * .08:
            lines.append(Line(origin + horizontal * (low + offset) + vertical * low,
                              origin + horizontal * (high + offset) + vertical * high))
    return lines

def surface(bounds, bottom, top, color, scale, spacing=.18, angle=0):
    x0, y0, x1, y1 = bounds
    box = BoundingBox(Point3d(x0 * scale, y0 * scale, bottom * scale),
                      Point3d(x1 * scale, y1 * scale, top * scale))
    brep = box.ToBrep()
    lines = []
    z = Vector3d.ZAxis
    for x, y, axis, width in (
        (x0, y0-.002, Vector3d.XAxis, x1-x0),
        (x0, y1+.002, Vector3d.XAxis, x1-x0),
        (x0-.002, y0, Vector3d.YAxis, y1-y0),
        (x1+.002, y0, Vector3d.YAxis, y1-y0),
    ):
        if spacing:
            lines.extend(face_hatch(Point3d(x*scale,y*scale,bottom*scale),
                                    axis,z,width*scale,(top-bottom)*scale,spacing*scale))
    if spacing:
        lines.extend(face_hatch(Point3d(x0*scale,y0*scale,(top+.002)*scale),
                                Vector3d.XAxis,Vector3d.YAxis,
                                (x1-x0)*scale,(y1-y0)*scale,spacing*scale))
    if angle:
        rotation = Transform.Rotation(angle, z, Point3d(HINGE[0]*scale,HINGE[1]*scale,0))
        brep.Transform(rotation)
        lines = [Line(rotation * line.From, rotation * line.To) for line in lines]
    material = Rhino.Display.DisplayMaterial(Color.FromArgb(*color))
    edges = [edge.DuplicateCurve() for edge in brep.Edges]
    return brep, material, Array[Line](lines), edges

def gate_bounds(opened):
    return (4.1, 4.4, 4.3, 6.3) if opened else (4.1, 4.4, 6, 4.6)

def contains(bounds, x, y, margin=0):
    x0, y0, x1, y1 = bounds
    return x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin

class Overlay(Rhino.Display.DisplayConduit):
    def __init__(self, game):
        super().__init__()
        self.game = game

    def CalculateBoundingBox(self, args):
        if args.Viewport.Id == self.game.viewport.Id:
            args.IncludeBoundingBox(self.game.extents)

    def PostDrawObjects(self, args):
        game = self.game
        if args.Viewport.Id != game.viewport.Id:
            return
        pieces = game.room + [game.gates[game.frame], game.exit_panels[game.opened],
                              game.switch_panels[game.near_switch() and not game.opened]]
        for brep, material, _, _ in pieces:
            args.Display.DrawBrepShaded(brep, material)
        for _, _, lines, edges in pieces:
            if len(lines):
                args.Display.DrawLines(lines, HATCH, 1)
            for edge in edges:
                args.Display.DrawCurve(edge, INK, 2)

    def DrawForeground(self, args):
        game = self.game
        if args.Viewport.Id != game.viewport.Id:
            return
        d = args.Display
        width, height = d.FrameSize.Width, d.FrameSize.Height
        if width < 190 or height < 140:
            return
        def panel(x, y, w, h, fill):
            d.Draw2dRectangle(Rectangle(x,y,w,h), INK, 2, fill)
        def label(value,x,y,color,points):
            d.Draw2dText(value,color,Point2d(x,y),False,points)
        panel(19,20,150,31,YELLOW)
        d.Draw2dLine(Point(172,49),Point(184,21),YELLOW,6)
        label("展室解謎",31,27,INK,18)
        panel(23,56,111,28,INK)
        label(game.clock(),34,61,YELLOW,17)
        y = height - 72
        panel(19,y,min(380,width-38),47,INK)
        d.Draw2dLine(Point(21,y),Point(min(398,width-20),y),YELLOW,3)
        label(game.message(),31,y+14,PAPER,16)
        if game.show_map and width >= 420 and height >= 250:
            self.draw_map(d,width-120,25)

    def draw_map(self, d, x, y):
        d.Draw2dRectangle(Rectangle(x,y,100,124),INK,2,PAPER)
        def pt(a,b):
            return Point(int(x+17+11*a),int(y+110-10*b))
        for a,b,c,e in [(0,0,6,0),(6,0,6,9),(6,9,0,9),(0,9,0,0),(0,4.5,4.2,4.5)]:
            d.Draw2dLine(pt(a,b),pt(c,e),INK,2)
        game = self.game
        angle = game.frame * math.pi / (2 * (len(game.gates)-1))
        d.Draw2dLine(pt(*HINGE),pt(HINGE[0]+1.8*math.cos(angle),
                                  HINGE[1]+1.8*math.sin(angle)),HATCH,3)
        for a,b,fill in [(3.85,3.575,HATCH),(5.05,8.75,YELLOW),(game.x,game.y,INK)]:
            marker = pt(a,b)
            d.Draw2dRectangle(Rectangle(marker.X-3,marker.Y-3,7,7),INK,1,fill)
        heading = math.radians(game.heading)
        d.Draw2dLine(pt(game.x,game.y),pt(game.x+.8*math.sin(heading),
                                          game.y+.8*math.cos(heading)),INK,2)

class Exhibit:
    def __init__(self, doc, view):
        self.doc = doc
        self.view = view
        self.viewport = view.ActiveViewport
        self.projection = Rhino.DocObjects.ViewInfo(self.viewport)
        self.scale = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)
        self.up = self.viewport.CameraUp
        self.lens = self.viewport.Camera35mmLensLength
        self.grid = self.viewport.ConstructionGridVisible
        self.axes = self.viewport.ConstructionAxesVisible
        self.world_axes = self.viewport.WorldAxesVisible
        self.closed = False
        scale = self.scale
        self.extents = BoundingBox(Point3d(-0.2*scale,-0.2*scale,-0.2*scale),
                                   Point3d(6.2*scale,9.2*scale,3*scale))
        self.room = [surface(bounds, 0, 2.9, (250,249,243), scale)
                     for _, *bounds in WALLS]
        self.room.append(surface((0,0,6,9), -.2, 0, (235,234,228), scale,.52))
        self.exit_panels = {ready:surface(EXIT,0,2.45,
                           (255,222,63) if ready else (208,208,205),scale,.26)
                           for ready in (False,True)}
        self.switch_panels = {ready:surface(SWITCH,0,1.12,
                             (255,222,63) if ready else (222,219,210),scale,.11)
                             for ready in (False,True)}
        self.gates = [surface(gate_bounds(False),0,2.7,(239,233,214),scale,.13,
                             i*math.pi/40) for i in range(21)]
        self.timer = ef.UITimer()
        self.timer.Interval = .04
        self.timer.Elapsed += self.tick
        self.show_map = True
        self.overlay = Overlay(self)
        self.form = ef.Form()
        self.form.Title = "Rhino 展室解謎"
        self.form.Resizable = False
        self.form.Topmost = False
        self.form.Owner = Rhino.UI.RhinoEtoApp.MainWindowForDocument(doc)
        self.form.Location = ed.Point(35, 160)
        self.form.Closed += self.cleanup
        self.status = ef.Label()
        self.controls = {
            ef.Keys.W:lambda: self.move(.32,0), ef.Keys.S:lambda: self.move(-.32,0),
            ef.Keys.A:lambda: self.move(0,-.32), ef.Keys.D:lambda: self.move(0,.32),
            ef.Keys.Q:lambda: self.turn(-15), ef.Keys.E:lambda: self.interact(),
            ef.Keys.M:self.toggle_map, ef.Keys.R:lambda: self.restart(), ef.Keys.Right:lambda: self.turn(15),
            ef.Keys.Left:lambda: self.turn(-15), ef.Keys.Escape:self.form.Close,
        }
        layout = ef.DynamicLayout()
        layout.Padding = ed.Padding(12)
        layout.Spacing = ed.Size(6,6)
        instructions = ef.Label()
        instructions.Text = "靠近控制台開啟隔牆，再走到亮黃出口。"
        layout.AddRow(instructions)
        layout.AddRow(self.status)
        layout.AddRow(self.button("Q 左轉", lambda: self.turn(-15)),
                      self.button("W 前進", lambda: self.move(.32,0)),
                      self.button("→ 右轉", lambda: self.turn(15)))
        layout.AddRow(self.button("A 左移", lambda: self.move(0,-.32)),
                      self.button("S 後退", lambda: self.move(-.32,0)),
                      self.button("D 右移", lambda: self.move(0,.32)))
        layout.AddRow(self.button("E 互動", self.interact),
                      self.button("R 重玩", self.restart),
                      self.button("Esc 離開", self.form.Close))
        layout.AddRow(self.button("M 切換地圖", self.toggle_map))
        self.form.Content = layout
        self.form.KeyDown += self.on_key

    def button(self, caption, action):
        button = ef.Button()
        button.Text = caption
        button.Click += lambda sender, args: action()
        button.KeyDown += self.on_key
        return button

    def on_key(self, sender, args):
        action = self.controls.get(args.KeyData & ef.Keys.KeyMask)
        if action and not args.Handled:
            args.Handled = True
            action()

    def start(self):
        self.viewport.ConstructionGridVisible = False
        self.viewport.ConstructionAxesVisible = False
        self.viewport.WorldAxesVisible = False
        self.viewport.Camera35mmLensLength = 27
        self.overlay.Enabled = True
        self.restart()
        self.form.Show()
        self.timer.Start()

    def restart(self):
        self.frame = 0
        self.animating = False
        self.x, self.y, self.heading = 3.0, 1.15, 0
        self.opened = False
        self.elapsed = None
        self.started = time.monotonic()
        self.update()

    def blocked(self, x, y):
        obstacles = [bounds for _, *bounds in WALLS]
        obstacles += [SWITCH, gate_bounds(self.opened)]
        return any(contains(bounds,x,y,.16) for bounds in obstacles)

    def move(self, forward, sideways):
        if self.elapsed is not None or self.animating:
            return
        angle = math.radians(self.heading)
        dx = math.sin(angle)*forward + math.cos(angle)*sideways
        dy = math.cos(angle)*forward - math.sin(angle)*sideways
        # Two smaller steps keep thin barriers solid, including at corners.
        for _ in range(2):
            if not self.blocked(self.x+dx/2, self.y):
                self.x += dx/2
            if not self.blocked(self.x, self.y+dy/2):
                self.y += dy/2
        if self.opened and contains(EXIT,self.x,self.y,.27):
            self.elapsed = time.monotonic()-self.started
        self.update()

    def turn(self, degrees):
        self.heading += degrees
        self.update()

    def near_switch(self):
        return math.hypot(self.x-3.85, self.y-3.575) <= 1.2

    def interact(self):
        if self.near_switch() and not self.opened and not self.animating:
            self.animating = True
        self.update()

    def toggle_map(self):
        self.show_map = not self.show_map
        self.view.Redraw()

    def tick(self, sender=None, args=None):
        if self.animating:
            self.frame += 1
            if self.frame == len(self.gates)-1:
                self.animating = False
                self.opened = True
                self.status.Text = self.message()
        if self.elapsed is None:
            self.view.Redraw()

    def clock(self):
        elapsed = time.monotonic()-self.started if self.elapsed is None else self.elapsed
        return "{:02d}:{:04.1f}".format(int(elapsed)//60,elapsed%60)

    def message(self):
        if self.elapsed is not None:
            return "通關完成   /   R 重玩"
        if self.animating:
            return "隔牆旋轉中"
        if self.opened:
            return "前往亮黃出口"
        if self.near_switch():
            return "E   /   啟動旋轉隔牆"
        return "接近牆前的控制台"

    def update(self):
        angle = math.radians(self.heading)
        eye = Point3d(self.x*self.scale,self.y*self.scale,(1.63+getattr(self,"elevation",0))*self.scale)
        direction = Vector3d(math.sin(angle),math.cos(angle),math.tan(math.radians(getattr(self,"pitch",0))))
        self.viewport.SetCameraLocations(eye+direction*(2*self.scale),eye)
        self.viewport.CameraUp = Vector3d.ZAxis
        self.status.Text = self.message()
        self.view.Redraw()

    def cleanup(self, sender=None, args=None):
        if self.closed:
            return
        self.closed = True
        self.timer.Stop()
        self.overlay.Enabled = False
        try:
            self.viewport.SetViewProjection(self.projection.Viewport, True)
            self.viewport.CameraUp = self.up
            self.viewport.Camera35mmLensLength = self.lens
            self.viewport.ConstructionGridVisible = self.grid
            self.viewport.ConstructionAxesVisible = self.axes
            self.viewport.WorldAxesVisible = self.world_axes
            if self.original_view is not None:
                self.doc.Views.ActiveView = self.original_view
            self.view.Redraw()
        finally:
            if scriptcontext.sticky.get(SESSION_KEY) is self:
                scriptcontext.sticky.pop(SESSION_KEY)

ARENA = [(-.2,0,0,24),(18,0,18.2,24),(0,-.2,18,0),(0,24,18,24.2),
         (6.0,11.7,12,13.1),(3,16.98,6,19),(12,17,15,21),(8,19,10,22),
         (3,5,4,6),(13,6,14,7),(6,8,7,9),(10,4,11,5),(14,10,15,11),
         (8.3,4.9,9.7,5.65),(6.35,15.15,7.4,15.8)]
HEIGHTS = (3.2,3.2,3.2,3.2,2.8,4.8,5.5,4.2,2.9,3.4,3.2,3.1,3.5,.55,.55)
# Terraced hill and a staircase leading to the town's second-floor plaza.
STAIRS = [(3.55,13.5+i*.29,5.35,13.5+(i+1)*.29) for i in range(12)]
HILL = [(12-.42*i,8-.35*i,13+.42*i,9+.35*i) for i in range(4)]
ARENA += STAIRS + HILL + [(3.0,16.98,7.7,19.6),(6.5,17.45,7.45,18.35)]
HEIGHTS += tuple(.20*(i+1) for i in range(12)) + (1.0,.75,.50,.25,2.4,3.35)
# The plaza replaces the tall solid building beneath this footprint.
HEIGHTS = HEIGHTS[:5]+(2.4,)+HEIGHTS[6:]
BODY_ZONES = (("頭部",1.43,1.79,.145,.135,60),
              ("軀幹",.76,1.43,.24,.15,34),
              ("手臂",.94,1.34,.32,.15,24),
              ("腿部",.04,.76,.21,.12,18))
LOADOUT = (("脈衝步槍",12,.24,1.0),("離子狙擊槍",5,.68,1.55))
TEAM = [Color.FromArgb(78,232,245), Color.FromArgb(255,87,151)]
CAD_SKY = Color.FromArgb(24,20,38)
CAD_LINE = Color.FromArgb(197,211,220)
CAD_HATCH = Color.FromArgb(103,126,145)
CAD_HUD = Color.FromArgb(242,202,107)
CAD_PANEL = Color.FromArgb(29,22,43)

def crate_braces(bounds, scale):
    x0,y0,x1,y1 = bounds
    segments = []
    for y in (y0-.004,y1+.004):
        for z in (.18,1.72):
            segments.append(((x0+.10,y,z),(x1-.10,y,z)))
        for a,b in ((x0+.12,x1-.12),(x1-.12,x0+.12)):
            segments.append(((a,y,.2),(b,y,1.7)))
    for x in (x0-.004,x1+.004):
        segments.append(((x,y0,.2),(x,y1,1.7)))
        segments.append(((x,y1,.2),(x,y0,1.7)))
    return Array[Line]([Line(Point3d(*(v*scale for v in a)),
                             Point3d(*(v*scale for v in b))) for a,b in segments])

def actor_parts(scale, team):
    shell = (74,95,112) if team==0 else (114,76,70)
    trim = (118,154,173) if team==0 else (170,111,94)
    pieces = [
        ((-.21,-.12,-.04,.12),.04,.82,shell),
        ((.04,-.12,.21,.12),.04,.82,shell),
        ((-.24,-.15,.24,.15),.76,1.42,shell),
        ((-.32,-.1,-.24,.14),.94,1.34,trim),
        ((.24,-.1,.32,.14),.94,1.34,trim),
        ((-.145,-.13,.145,.13),1.44,1.79,trim),
        ((-.111,-.141,.111,-.128),1.57,1.67,(30,39,49)),
    ]
    return [surface(box,low,high,color,scale,0) for box,low,high,color in pieces]

def ray_box(x,y,dx,dy,box,vertical=None):
    near, far = 0.0, float("inf")
    axes = [(x,dx,box[0],box[2]),(y,dy,box[1],box[3])]
    if vertical is not None:
        axes.append(vertical)
    for value, direction, lo, hi in axes:
        if abs(direction) < 1e-9:
            if not lo <= value <= hi:
                return float("inf")
            continue
        a,b = sorted(((lo-value)/direction,(hi-value)/direction))
        near,far = max(near,a),min(far,b)
        if near > far:
            return float("inf")
    return near

def section_surfaces(game):
    from Rhino.DocObjects import HatchPattern, SectionStyle
    from Rhino.Geometry import Hatch
    specifications = [
        ("展室_牆體碎紋", HatchPattern.Defaults.Dash, .85, .38, (144,163,177)),
        ("展室_貨箱雙線", HatchPattern.Defaults.Hatch2, .62, .72, (190,164,132)),
        ("展室_地坪方格", HatchPattern.Defaults.Grid, 2.2, 0, (98,124,140)),
    ]
    styles = []
    for name,pattern,spacing,angle,color in specifications:
        style = game.doc.SectionStyles.FindName(name)
        if style is None:
            style = SectionStyle()
            style.Name = name
            style.HatchIndex = pattern.Index
            style.HatchScale = spacing*game.scale
            style.HatchRotationRadians = angle
            style.HatchPatternColor = Color.FromArgb(*color)
            style.BoundaryColor = CAD_LINE
            style.BoundaryVisible = True
            if game.doc.SectionStyles.Add(style)<0:
                raise RuntimeError(name)
        styles.append(style)
    room = []
    for i,(body,material,_,edges) in enumerate(game.room):
        style = styles[2 if i==len(game.room)-1 else int(i>=5)]
        defaults = [getattr(HatchPattern.Defaults,n) for n in ("Dash","Grid","Grid60","Hatch1","Hatch2","Hatch3","Plus","Squares","Solid")]
        pattern = next((p for p in defaults if p.Index==style.HatchIndex),None)
        if pattern is None:
            pattern = game.doc.HatchPatterns.FindIndex(style.HatchIndex)
        segments = []
        for face in body.Faces:
            outline = face.OuterLoop.To3dCurve()
            normal = face.NormalAt(face.Domain(0).Mid,face.Domain(1).Mid)
            outline.Translate(normal*(.001*game.scale))
            hatches = Hatch.Create(outline,style.HatchIndex,style.HatchRotationRadians,
                                   max(.10*game.scale,style.HatchScale),game.doc.ModelAbsoluteTolerance)
            for hatch in hatches or []:
                _,lines,_ = hatch.CreateDisplayGeometry(pattern,1)
                segments.extend(lines or [])
        room.append((body,material,Array[Line](segments),edges))
    game.room = room
    game.surface_styles = styles

class ArenaOverlay(Rhino.Display.DisplayConduit):
    def __init__(self,game):
        super().__init__()
        self.game = game

    def CalculateBoundingBox(self,args):
        if args.Viewport.Id == self.game.viewport.Id:
            args.IncludeBoundingBox(self.game.extents)

    def PreDrawObjects(self,args):
        if args.Viewport.Id == self.game.viewport.Id:
            args.Display.ClearFrameBuffer(CAD_SKY)

    def PostDrawObjects(self,args):
        game = self.game
        if args.Viewport.Id != game.viewport.Id:
            return
        for brep, material, _, _ in game.room:
            args.Display.DrawBrepShaded(brep,material)
        for i,(_, _, lines, edges) in enumerate(game.room):
            style = game.surface_styles[2 if i==len(game.room)-1 else int(i>=5)]
            args.Display.DrawLines(lines,style.HatchPatternColor,1)
            if style.BoundaryVisible:
                for edge in edges:
                    args.Display.DrawCurve(edge,style.BoundaryColor,1)
        z = 2.48*game.scale
        for x1,y1,x2,y2,color in ((0,.03,18,.03,TEAM[0]),(0,23.97,18,23.97,TEAM[1]),
                                 (.03,0,.03,24,TEAM[0]),(17.97,0,17.97,24,TEAM[1])):
            wire = Line(Point3d(x1*game.scale,y1*game.scale,z),
                        Point3d(x2*game.scale,y2*game.scale,z))
            args.Display.DrawLine(wire,Color.FromArgb(85,color),5)
            args.Display.DrawLine(wire,color,2)
        for body,material,lines,edges in game.canopies:
            args.Display.DrawBrepShaded(body,material)
            args.Display.DrawLines(lines,Color.FromArgb(77,137,97),1)
        args.Display.DrawLines(game.plaza_edges,TEAM[0],2)
        for braces in game.crate_lines:
            args.Display.DrawLines(braces,CAD_LINE,1)
        for bot in game.bots:
            death = bot.get("death_at")
            if bot["hp"] <= 0 and death is None:
                continue
            x,y = bot["x"],bot["y"]
            p = Point3d(x*game.scale,y*game.scale,.92*game.scale)
            d = args.Display
            pose = Transform.Translation(Vector3d(p.X,p.Y,0))
            if death is not None:
                fall = min(1,max(0,(time.monotonic()-death)/.62))
                pose = pose * Transform.Rotation(fall*math.pi/2,Vector3d.XAxis,Point3d.Origin)
            elif "hit_at" in bot:
                impact = max(0,1-(time.monotonic()-bot["hit_at"])/.24)
                pose = pose * Transform.Rotation(.19*impact,Vector3d.YAxis,Point3d.Origin)
            pose = pose * Transform.Rotation(bot.get("facing",0),Vector3d.ZAxis,Point3d.Origin)
            walking = death is None and time.monotonic()-bot.get("step_at",0)<.12
            gait = math.sin(bot.get("stride",0))*.52 if walking else 0
            for index,(body,material,_,edges) in enumerate(game.models[bot["team"]]):
                swing = (1,-1,0,-.65,.65,0,0)[index]
                pivot = Point3d(0,0,(.8 if index<2 else 1.32)*game.scale)
                rotation = Transform.Rotation(gait*swing,Vector3d.XAxis,pivot)
                d.PushModelTransform(pose * rotation)
                try:
                    d.DrawBrepShaded(body,material)
                    for edge in edges:
                        d.DrawCurve(edge,TEAM[bot["team"]],1)
                finally:
                    d.PopModelTransform()

    def DrawForeground(self,args):
        game = self.game
        if args.Viewport.Id != game.viewport.Id:
            return
        d = args.Display
        w,h = d.FrameSize.Width,d.FrameSize.Height
        if w < 220 or h < 180:
            return
        def panel(x,y,width,height,fill):
            d.Draw2dRectangle(Rectangle(x,y,width,height),CAD_HATCH,1,fill)
        def label(value,x,y,color,size):
            d.Draw2dText(value,color,Point2d(x,y),False,size)
        size = min(310,(w-104)//2)
        lime = Color.FromArgb(154,230,74)
        gold = Color.FromArgb(255,207,73)
        team_hp = [
            (game.hp+sum(bot["hp"] for bot in game.bots if bot["team"]==0))/5,
            sum(bot["hp"] for bot in game.bots if bot["team"]==1)/5,
        ]
        for team,px in enumerate((12,w-12-size)):
            d.Draw2dRectangle(Rectangle(px+3,38,size,31),INK,0,INK)
            d.Draw2dRectangle(Rectangle(px,35,size,31),TEAM[team],2,CAD_PANEL)
            count = max(1,(size-8)//9)
            for index in range(count):
                pos = index if team==0 else count-1-index
                xx = px+4+pos*9
                fill = lime if (index+.5)*100/count <= team_hp[team] else Color.FromArgb(55,47,71)
                d.Draw2dRectangle(Rectangle(xx,39,8,12),INK,0,fill)
            meter = game.ammo/game.capacity if team==0 else sum(
                bot["hp"]>0 for bot in game.bots if bot["team"]==1)/5
            length = round((size-8)*meter)
            if length:
                xx = px+4 if team==0 else px+size-4-length
                d.Draw2dRectangle(Rectangle(xx,55,length,6),INK,0,gold)
            label("藍隊  /  彈量" if team==0 else "紅隊  /  存活",px,13,TEAM[team],14)
        d.Draw2dText(game.clock(),gold,Point2d(w//2,26),True,22)
        d.Draw2dText("{:02d} : {:02d}".format(*game.score),Color.White,Point2d(w//2,55),True,14)
        label("HP  {:03d}".format(game.hp),20,h-30,CAD_HUD,21)
        label("{:02d} / {:02d}".format(game.ammo,game.capacity),w-105,h-30,CAD_HUD,21)
        label(LOADOUT[game.weapon][0],w-125,h-51,CAD_LINE,15)
        if w >= 440:
            box_width = min(276,w-220)
            panel((w-box_width)//2,84,box_width,25,CAD_PANEL)
            label(game.message(),(w-box_width)//2+10,89,CAD_LINE,13)
        panel(20,h-48,124,12,CAD_PANEL)
        if game.hp:
            panel(21,h-47,max(1,int(122*game.hp/100)),10,lime if game.hp>30 else TEAM[1])
        if time.monotonic()-game.player_hit_at < .25:
            d.Draw2dRectangle(Rectangle(5,5,w-10,h-10),TEAM[1],5,Color.Transparent)
            label(game.player_hit_zone,20,h-69,TEAM[1],14)
        x,y = w//2,h//2
        ink = CAD_HUD if time.monotonic() < game.flash_until else Color.White
        gap = 6+max(0,int(13*(1-(time.monotonic()-game.shot_at)/.22)))
        if game.scoped:
            gap = 3
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            start = Point(x+dx*gap,y+dy*gap)
            end = Point(x+dx*(gap+10),y+dy*(gap+10))
            d.Draw2dLine(start,end,INK,4)
            d.Draw2dLine(start,end,ink,2)
        d.Draw2dRectangle(Rectangle(x-1,y-1,3,3),INK,1,ink)
        if time.monotonic() < game.flash_until:
            for sx in (-1,1):
                for sy in (-1,1):
                    d.Draw2dLine(Point(x+sx*6,y+sy*6),Point(x+sx*12,y+sy*12),CAD_HUD,2)
        now = time.monotonic()
        active = not game.waiting and not game.result
        if active:
            heading = math.radians(game.heading)
            for bot in game.bots:
                dx,dy = bot["x"]-game.x,bot["y"]-game.y
                if bot["team"] != 1 or bot["hp"] <= 0 or dx*math.sin(heading)+dy*math.cos(heading) <= 0:
                    continue
                length = math.hypot(dx,dy)
                if not game.xray and game.cover(game.x,game.y,dx/length,dy/length) < length-.3:
                    continue
                pt = args.Viewport.WorldToClient(Point3d(bot["x"]*game.scale,bot["y"]*game.scale,1.15*game.scale))
                if 12 < pt.X < w-12 and 12 < pt.Y < h-12:
                    px,py = int(pt.X),int(pt.Y)-20
                    panel(px-18,py,36,6,CAD_PANEL)
                    panel(px-17,py+1,max(1,int(34*bot["hp"]/100)),4,TEAM[1])
                    if not game.xray:
                        continue
                    for sx in (-1,1):
                        for sy in (-1,1):
                            px,py = int(pt.X)+sx*10,int(pt.Y)+sy*10
                            d.Draw2dLine(Point(px,py),Point(px-sx*5,py),TEAM[1],2)
                            d.Draw2dLine(Point(px,py),Point(px,py-sy*5),TEAM[1],2)
        modes = []
        if game.xray: modes.append("透視")
        if game.power: modes.append("強化武器")
        if game.shield_until > now: modes.append("無敵 {}s".format(math.ceil(game.shield_until-now)))
        if modes:
            label(" / ".join(modes),20,78,CAD_HUD,16)
        if game.show_map and w > 420 and h > 250:
            map_y = h-196
            panel(w-136,map_y,119,137,CAD_PANEL)
            def marker(a,b):
                return Point(int(w-126+a*5.35),int(map_y+128-b*4.8))
            for a,b,c,e in ARENA:
                p,q = marker(a,e),marker(c,b)
                panel(p.X,p.Y,max(1,q.X-p.X),max(1,q.Y-p.Y),CAD_HATCH)
            for bot in game.bots:
                if (bot["team"] == 0 or game.xray) and bot["hp"] > 0:
                    p = marker(bot["x"],bot["y"])
                    panel(p.X-2,p.Y-2,5,5,TEAM[bot["team"]])
            p = marker(game.x,game.y)
            panel(p.X-3,p.Y-3,7,7,CAD_HUD)
            angle = math.radians(game.heading)
            d.Draw2dLine(p,marker(game.x+.8*math.sin(angle),
                                  game.y+.8*math.cos(angle)),CAD_HUD,1)

        if active and now >= game.ready_at:
            fired = max(0.0,1-(now-game.shot_at)/.18)
            bx,by = w//2,h-8+int(24*fired)
            unit = max(4,min(11,h//72,w//50))
            accent = TEAM[1] if game.power else TEAM[0]
            reload_motion = 0
            if game.reload_until > now:
                progress = 1-(game.reload_until-now)/1.15
                reload_motion = math.sin(math.pi*max(0,progress))
                by += int(58*reload_motion)
                bx += int(50*reload_motion)
                panel(x-77,h-83,154,17,CAD_PANEL)
                panel(x-75,h-81,max(1,int(150*progress)),13,accent)
                label("更換彈匣",x-35,h-106,CAD_HUD,17)
            muzzle = -20 if game.weapon else -17
            if not game.scoped:
                if game.weapon:
                    panel(bx-2*unit,by-20*unit,4*unit,7*unit,CAD_SKY)
                    panel(bx-3*unit,by-13*unit,6*unit,3*unit,CAD_PANEL)
                for px,py,pw,ph,fill in (
                    (-8,-5,16,7,INK),(-6,-8,12,6,CAD_PANEL),
                    (-4,-12,8,8,CAD_SKY),(-3,-15,6,5,CAD_PANEL),
                    (-2,-17,4,3,INK),(-1,-16,2,2,accent),
                    (-3,-10,6,1,CAD_LINE),(-2,-6,4,1,accent)):
                    d.Draw2dRectangle(Rectangle(bx+px*unit,by+py*unit,pw*unit,ph*unit),
                                      INK,0,fill)
                for rib in range(3):
                    d.Draw2dLine(Point(bx-3*unit,by-(7+rib)*unit),
                                 Point(bx+3*unit,by-(7+rib)*unit),INK,2)
                d.Draw2dRectangle(Rectangle(bx-unit,by-12*unit,2*unit,unit),
                                  INK,1,accent)
                # Offset plates create a visible top face and a shaded side face.
                for level in range(4):
                    d.Draw2dLine(Point(bx-4*unit+level*2,by-12*unit-level*2),
                                 Point(bx+4*unit+level*2,by-12*unit-level*2),CAD_LINE,2)
                d.Draw2dLine(Point(bx+5*unit,by-8*unit),Point(bx+3*unit,by-15*unit),accent,3)
                if reload_motion:
                    panel(bx-6*unit,by-3*unit+int(28*reload_motion),3*unit,6*unit,CAD_SKY)
            else:
                span = min(w,h)//3
                d.Draw2dRectangle(Rectangle(x-span,y-span,span*2,span*2),accent,2,Color.Transparent)
                for offset in (-36,-24,24,36):
                    d.Draw2dLine(Point(x+offset,y-4),Point(x+offset,y+4),accent,1)
                    d.Draw2dLine(Point(x-4,y+offset),Point(x+4,y+offset),accent,1)
                label("SCOPE",x-span+8,y-span+8,accent,16)
            if fired > 0:
                origin = Point(x,y+12) if game.scoped else Point(bx,by+muzzle*unit)
                glow = TEAM[1] if game.weapon else TEAM[0]
                d.Draw2dLine(origin,Point(x,y),Color.FromArgb(int(135*fired),glow),8)
                d.Draw2dLine(origin,Point(x,y),Color.FromArgb(int(255*fired),Color.White),2)
                for index in range(10):
                    angle = index*math.tau/10
                    radius = 10+32*(1-fired)
                    end = Point(origin.X+int(math.cos(angle)*radius),origin.Y+int(math.sin(angle)*radius))
                    d.Draw2dLine(origin,end,Color.FromArgb(int(255*fired),glow if index%2 else CAD_HUD),2)
            if game.shot_feedback and now-game.shot_at < .55:
                d.Draw2dText(game.shot_feedback,INK,Point2d(w//2+2,h//2+28),True,26)
                d.Draw2dText(game.shot_feedback,CAD_HUD,Point2d(w//2,h//2+26),True,26)

        opening = active and game.ready_at <= now < game.ready_at+.65
        if opening or game.waiting or game.result or now < game.ready_at:
            title = game.result or ("開始回合" if game.waiting else str(math.ceil(game.ready_at-now)))
            hint = "R  新回合" if game.result else ("ENTER  開始" if game.waiting else "準備")
            if opening:
                title,hint = "開戰",""
            accent = TEAM[1] if game.result == "紅隊獲勝" else TEAM[0] if game.result == "藍隊獲勝" else CAD_HUD
            bw = min(720,w-24)
            bh = min(168,h-20)
            bx,by = (w-bw)//2,(h-bh)//2
            title_size = max(30,min(84,int(bw*.135),int(bh*.56)))
            d.Draw2dRectangle(Rectangle(bx+9,by+8,bw,bh),INK,0,INK)
            d.Draw2dRectangle(Rectangle(bx,by,bw,bh),accent,5,CAD_PANEL)
            for px,py in ((bx,by),(bx+bw-12,by),(bx,by+bh-12),(bx+bw-12,by+bh-12)):
                d.Draw2dRectangle(Rectangle(px,py,12,12),INK,0,accent)
            for stripe in range(3):
                offset = stripe*9
                d.Draw2dLine(Point(bx+14+offset,by+28),Point(bx+34+offset,by+9),accent,3)
                d.Draw2dLine(Point(bx+bw-34-offset,by+bh-9),Point(bx+bw-14-offset,by+bh-28),accent,3)
            title_y = by+int(bh*.39)
            d.Draw2dText(title,INK,Point2d(w//2+4,title_y+4),True,title_size)
            d.Draw2dText(title,accent,Point2d(w//2,title_y),True,title_size)
            d.Draw2dText(hint,Color.White,Point2d(w//2,by+int(bh*.81)),True,max(19,min(28,bw//19)))


class ArenaMouse(Rhino.UI.MouseCallback):
    def __init__(self,game):
        super().__init__()
        self.game = game
        self.last_x = None

    def active(self,event):
        g = self.game
        return (not g.closed and not g.waiting and not g.result and event.View
                and event.View.ActiveViewport.Id == g.viewport.Id)

    def OnMouseLeave(self,event):
        self.last_x = None

    def OnMouseMove(self,event):
        if not self.active(event):
            self.last_x = None
            return
        x,y = event.ViewportPoint.X,event.ViewportPoint.Y
        if self.last_x is not None:
            old_x,old_y = self.last_x
            self.game.pitch = max(-65,min(65,self.game.pitch-(y-old_y)*.27))
            self.game.turn((x-old_x)*(.15 if self.game.scoped else .36))
        self.last_x = (x,y)

    def OnMouseDown(self,event):
        if self.active(event):
            event.Cancel = True
            if event.MouseButton == Rhino.UI.MouseButton.Left:
                self.game.tag()
            elif event.MouseButton == Rhino.UI.MouseButton.Right:
                self.game.toggle_scope()

    def OnMouseDoubleClick(self,event):
        if self.active(event):
            event.Cancel = True

    def OnMouseUp(self,event):
        if self.active(event):
            event.Cancel = True

class Arena(Exhibit):
    def start(self):
        super().start()
        self.mouse = ArenaMouse(self)
        self.mouse.Enabled = True
        from AppKit import NSEvent, NSEventMask, LocalEventHandler
        self.key_handler = LocalEventHandler(self.native_key)
        self.key_monitor = NSEvent.AddLocalMonitorForEventsMatchingMask(
            NSEventMask.KeyDown | NSEventMask.KeyUp,self.key_handler)

    def native_key(self,event):
        from AppKit import NSEventType, NSEventModifierMask
        if self.closed or event.ModifierFlags & (NSEventModifierMask.CommandKeyMask | NSEventModifierMask.ControlKeyMask):
            return event
        keys = {13:ef.Keys.W,1:ef.Keys.S,0:ef.Keys.A,2:ef.Keys.D,12:ef.Keys.Q,
                123:ef.Keys.Left,124:ef.Keys.Right,49:ef.Keys.Space,14:ef.Keys.E,
                15:ef.Keys.R,46:ef.Keys.M,36:ef.Keys.Enter,53:ef.Keys.Escape,
                18:ef.Keys.D1,19:ef.Keys.D2,122:ef.Keys.F1,120:ef.Keys.F2,99:ef.Keys.F3,96:ef.Keys.F5}
        key = keys.get(int(event.KeyCode))
        if key is None:
            return event
        down = event.Type == NSEventType.KeyDown
        if key in self.motion_keys:
            (self.held.add if down else self.held.discard)(key)
        elif down and not event.IsARepeat:
            self.controls[key]()
        return None

    def cleanup(self,sender=None,args=None):
        if getattr(self,"key_monitor",None) is not None:
            from AppKit import NSEvent
            NSEvent.RemoveMonitor(self.key_monitor)
            self.key_monitor = None
        if hasattr(self,"mouse"):
            self.mouse.Enabled = False
        super().cleanup(sender,args)

    motion_keys = {ef.Keys.W, ef.Keys.S, ef.Keys.A, ef.Keys.D,
                   ef.Keys.Left, ef.Keys.Right, ef.Keys.Q}

    def on_key(self,sender,args):
        key = args.KeyData & ef.Keys.KeyMask
        if key == ef.Keys.Space:
            args.Handled = True
            if not self.space_down:
                self.space_down = True
                self.jump()
        elif key in self.motion_keys:
            self.held.add(key)
            args.Handled = True
        else:
            super().on_key(sender,args)

    def release(self,sender,args):
        key = args.KeyData & ef.Keys.KeyMask
        if key == ef.Keys.Space:
            args.Handled = True
            self.space_down = False
        elif key in self.motion_keys:
            self.held.discard(key)
            args.Handled = True

    def button(self,caption,action):
        control = super().button(caption,action)
        control.KeyUp += self.release
        return control

    def clear_input(self,*args):
        self.space_down = False
        self.held.clear()

    def jump(self):
        if self.grounded and not self.waiting and not self.result and time.monotonic() >= self.ready_at:
            self.vertical_speed = 5.15
            self.grounded = False

    def floor_at(self):
        return max((height for box,height in zip(ARENA,HEIGHTS)
                    if height <= self.elevation + 1e-6 and contains(box,self.x,self.y,.18)),default=0.0)

    def update_jump(self,dt):
        floor = self.floor_at()
        if self.grounded and self.elevation > floor:
            self.grounded = False
        if self.grounded:
            return False
        next_z = self.elevation + self.vertical_speed*dt - 6.0*dt*dt
        self.vertical_speed -= 12.0*dt
        if self.vertical_speed <= 0 and next_z <= floor:
            self.elevation = floor
            self.vertical_speed = 0.0
            self.grounded = True
        else:
            self.elevation = next_z
        return True

    def player_blocked(self,x,y):
        clearance = self.elevation+(.26 if self.grounded else 1e-6)
        return any(clearance < height and contains(box,x,y,.18)
                   for box,height in zip(ARENA,HEIGHTS))

    def travel(self,dt):
        keys = self.held
        f = int(ef.Keys.W in keys)-int(ef.Keys.S in keys)
        s = int(ef.Keys.D in keys)-int(ef.Keys.A in keys)
        t = int(ef.Keys.Right in keys)-int(bool(keys & {ef.Keys.Left,ef.Keys.Q}))
        self.heading += t*110*dt
        jumping = self.update_jump(dt)
        if f or s:
            distance = 2.8*dt/math.hypot(f,s)
            self.move(f*distance,s*distance)
        elif t or jumping:
            self.update()

    def __init__(self,doc,view):
        self.space_down = False
        self.held = set()
        super().__init__(doc,view)
        self.form.KeyUp += self.release
        self.form.LostFocus += self.clear_input
        self.overlay = ArenaOverlay(self)
        self.form.Title = "Rhino 展室對抗"
        self.score = [0,0]
        self.controls[ef.Keys.Enter] = self.begin
        self.controls[ef.Keys.Space] = self.jump
        self.controls[ef.Keys.E] = self.reload
        self.controls[ef.Keys.D1] = lambda:self.switch_weapon(0)
        self.controls[ef.Keys.D2] = lambda:self.switch_weapon(1)
        self.controls[ef.Keys.F1] = lambda:self.toggle_cheat("xray")
        self.controls[ef.Keys.F2] = lambda:self.toggle_cheat("power")
        self.controls[ef.Keys.F3] = self.activate_shield
        self.controls[ef.Keys.F5] = self.restart
        layout = ef.DynamicLayout()
        layout.Padding = ed.Padding(12)
        layout.Spacing = ed.Size(6,6)
        self.status = ef.Label()
        layout.AddRow(self.status)
        layout.AddRow(self.button("← 左轉",lambda:self.turn(-6)),
                      self.button("W 前進",lambda:self.move(.32,0)),
                      self.button("→ 右轉",lambda:self.turn(6)))
        layout.AddRow(self.button("A 左移",lambda:self.move(0,-.32)),
                      self.button("S 後退",lambda:self.move(-.32,0)),
                      self.button("D 右移",lambda:self.move(0,.32)))
        layout.AddRow(self.button("Space 跳躍",self.jump),self.button("E 補充",self.reload),
                      self.button("R 新回合",self.restart))
        layout.AddRow(self.button("Enter 開始",self.begin),self.button("M 地圖",self.toggle_map),
                      self.button("Esc 離開",self.form.Close))
        layout.AddRow(self.button("F1 透視",lambda:self.toggle_cheat("xray")),
                      self.button("F2 強化",lambda:self.toggle_cheat("power")),
                      self.button("F3 無敵",self.activate_shield))
        layout.AddRow(self.button("1 脈衝步槍",lambda:self.switch_weapon(0)),
                      self.button("2 離子狙擊槍",lambda:self.switch_weapon(1)))
        self.form.Content = layout
        self.room = [surface(box,0,HEIGHTS[i],
                             (56,61,77) if i<8 or i>=27 or 15<=i<27 else (49,60,42),self.scale,.55)
                     for i,box in enumerate(ARENA)]
        self.room.append(surface((0,0,18,24),-.15,0,(40,53,49),self.scale,1.05))
        section_surfaces(self)
        self.crate_lines = [crate_braces(ARENA[i],self.scale) for i in (6,7)]
        self.plaza_edges = Array[Line]([
            Line(Point3d(x*self.scale,17.14*self.scale,2.41*self.scale),
                 Point3d(x*self.scale,19.45*self.scale,2.41*self.scale))
            for x in (3.17,5.62,7.54)])

        self.canopies = [surface((x-1,y-1,x1+1,y1+1),height-1,height+.45,
                                  (40,94,62),self.scale,.7)
                         for (x,y,x1,y1),height in zip(ARENA[8:13],HEIGHTS[8:13])]
        self.models = [actor_parts(self.scale,team) for team in range(2)]
        self.extents = BoundingBox(Point3d(-.2*self.scale,-.2*self.scale,-.15*self.scale),
                                  Point3d(18.2*self.scale,24.2*self.scale,5.5*self.scale))

    def begin(self):
        if self.waiting:
            self.restart()

    def toggle_cheat(self,name):
        setattr(self,name,not getattr(self,name))
        self.view.Redraw()

    def activate_shield(self):
        now = time.monotonic()
        if not self.waiting and not self.result and now >= max(self.ready_at,self.shield_until):
            self.shield_until = now+10
            self.view.Redraw()

    def restart(self):
        self.xray = self.power = False
        self.shield_until = 0
        self.held.clear()
        self.last_tick = time.monotonic()
        self.waiting = False
        self.x,self.y,self.heading = 9.0,1.35,0
        self.pitch = 0
        self.elevation = self.vertical_speed = 0.0
        self.grounded = True
        self.scoped = False
        self.viewport.Camera35mmLensLength = 27
        self.player_hit_at = -1e6
        self.player_hit_zone = ""
        self.weapon = 0
        self.magazines = [item[1] for item in LOADOUT]
        self.hp,self.ammo = 100,self.capacity
        self.elapsed,self.animating = None,False
        self.started = time.monotonic()
        self.ready_at = self.started + 3
        self.flash_until = self.next_shot = self.reload_until = 0
        self.shot_at = -1e6
        self.shot_feedback = ""
        self.result = ""
        self.bots = [{"x":x,"y":y,"hp":100,"team":team,"style":i%3,"lane":.65 if x<9 else 17.35,
                      "next":self.ready_at+1+i*.21}
                     for team,y,columns in [(0,2.1,(1.4,4.3,13.7,16.6)),
                                            (1,22,(1.2,4.1,9,13.9,16.8))]
                     for i,x in enumerate(columns)]
        self.update()

    def blocked(self,x,y):
        return any(contains(box,x,y,.18) for box in ARENA)

    def clock(self):
        if self.waiting:
            return '01:15'
        left = max(0,75-(time.monotonic()-self.ready_at)) if self.elapsed is None else self.elapsed
        return "{:02d}:{:02d}".format(int(min(75,left))//60,int(min(75,left))%60)

    def message(self):
        now = time.monotonic()
        if self.waiting:
            return "Enter 開始回合"
        if self.result:
            return self.result+"  /  R 新回合"
        if now < self.ready_at:
            return "準備  {}".format(math.ceil(self.ready_at-now))
        if now < self.reload_until:
            return "補充中"
        if self.ammo == 0:
            return "E 補充彈量"
        return "左鍵發射  /  Space 跳躍"

    def move(self,forward,sideways):
        if self.waiting or time.monotonic() < self.ready_at or self.result:
            return
        angle = math.radians(self.heading)
        dx = math.sin(angle)*forward + math.cos(angle)*sideways
        dy = math.cos(angle)*forward - math.sin(angle)*sideways
        for _ in range(2):
            if not self.player_blocked(self.x+dx/2,self.y):
                self.x += dx/2
                self.step_up()
            if not self.player_blocked(self.x,self.y+dy/2):
                self.y += dy/2
                self.step_up()
        self.update()

    def step_up(self):
        if self.grounded:
            self.elevation = max((height for box,height in zip(ARENA,HEIGHTS)
                                  if contains(box,self.x,self.y,.18)
                                  and self.elevation <= height <= self.elevation+.26),
                                 default=self.elevation)

    @property
    def capacity(self):
        return LOADOUT[self.weapon][1]

    def switch_weapon(self,weapon):
        if weapon == self.weapon:
            return
        self.magazines[self.weapon] = self.ammo
        self.weapon = weapon
        self.ammo = self.magazines[weapon]
        self.reload_until = 0
        self.scoped = False
        self.viewport.Camera35mmLensLength = 27
        self.shot_at = -1e6
        self.view.Redraw()

    def reload(self):
        now = time.monotonic()
        if not self.waiting and not self.result and self.ammo < self.capacity and not self.reload_until:
            self.reload_until = now+1.15
            self.update()

    def cover(self,x,y,dx,dy):
        return min(ray_box(x,y,dx,dy,box) for box in ARENA)

    def toggle_scope(self):
        if self.waiting or self.result or time.monotonic() < self.ready_at:
            return
        self.scoped = not self.scoped
        self.viewport.Camera35mmLensLength = 72 if self.scoped else 27
        self.view.Redraw()

    def tag(self):
        now = time.monotonic()
        if self.reload_until and now >= self.reload_until:
            self.ammo,self.reload_until = self.capacity,0
        if self.waiting or self.result or self.reload_until or not self.ammo or now < max(self.ready_at,self.next_shot):
            return
        self.next_shot = now+LOADOUT[self.weapon][2]
        self.ammo -= 1
        self.shot_at = now
        self.shot_feedback = ""
        angle = math.radians(self.heading)
        dx,dy = math.sin(angle),math.cos(angle)
        slope = math.tan(math.radians(self.pitch))
        nearest = min(ray_box(self.x,self.y,dx,dy,box,(1.63+self.elevation,slope,0,height))
                      for box,height in zip(ARENA,HEIGHTS))
        target = None
        for bot in self.bots:
            if bot["hp"] <= 0 or bot["team"]==0:
                continue
            x,y = bot["x"],bot["y"]
            for part,low,high,half_x,half_y,damage in BODY_ZONES:
                distance = ray_box(self.x,self.y,dx,dy,(x-half_x,y-half_y,x+half_x,y+half_y),
                                   (1.63+self.elevation,slope,low,high))
                if distance < nearest:
                    nearest,target,zone,amount = distance,bot,part,damage
        if target is not None:
            amount = min(target["hp"],100 if self.power else round(amount*LOADOUT[self.weapon][3]))
            self.damage_bot(target,amount,now)
            self.flash_until = now+.18
            self.shot_feedback = "{} −{}{}".format(zone,amount,"  擊倒" if target["hp"]==0 else "")
        self.status.Text = self.message()
        self.view.Redraw()

    def damage_bot(self,bot,amount,now):
        bot["hit_at"] = now
        bot["hp"] = max(0,bot["hp"]-amount)
        if bot["hp"] == 0:
            bot["death_at"] = now

    def tick(self,sender=None,args=None):
        now = time.monotonic()
        dt = min(.08,max(0,now-self.last_tick))
        self.last_tick = now
        if self.result or self.waiting:
            if self.result and now-self.round_end < .75:
                if self.hp==0:
                    fall = min(1,(now-self.round_end)/.62)
                    a = math.radians(self.heading)
                    eye = Point3d(self.x*self.scale,self.y*self.scale,(1.63+self.elevation-1.14*fall)*self.scale)
                    gaze = Vector3d(math.sin(a),math.cos(a),-.35*fall)
                    self.viewport.SetCameraLocations(eye+gaze*(2*self.scale),eye)
                self.view.Redraw()
            return
        if self.reload_until and now >= self.reload_until:
            self.ammo,self.reload_until = self.capacity,0
        if now >= self.ready_at:
            self.travel(dt)
            for bot in self.bots:
                if bot["hp"] > 0:
                    self.advance_bot(bot,now)
            allies = int(self.hp>0)+sum(b["hp"]>0 for b in self.bots if b["team"]==0)
            enemies = sum(b["hp"]>0 for b in self.bots if b["team"]==1)
            if self.hp <= 0 or not enemies or now-self.ready_at >= 75:
                winner = 1 if self.hp <= 0 else (0 if allies > enemies else 1 if enemies > allies else None)
                if winner is not None:
                    self.score[winner] += 1
                self.result = ("藍隊獲勝","紅隊獲勝")[winner] if winner is not None else "平手"
                self.round_end = now
                self.clear_input()
                self.elapsed = max(0,75-(now-self.ready_at))
        self.status.Text = self.message()
        self.view.Redraw()

    def advance_bot(self,bot,now):
        x,y,team = bot["x"],bot["y"],bot["team"]
        targets = [(b["x"],b["y"],b) for b in self.bots if b["team"]!=team and b["hp"]>0]
        if team==1 and self.hp>0:
            targets.append((self.x,self.y,None))
        for tx,ty,target in sorted(targets,key=lambda pos:math.hypot(pos[0]-x,pos[1]-y)):
            distance = math.hypot(tx-x,ty-y)
            if not .08 < distance < 5.8:
                continue
            if self.cover(x,y,(tx-x)/distance,(ty-y)/distance) >= distance:
                if now >= bot["next"]:
                    bot["next"] = now+1.55
                    if target is None:
                        if now >= self.shield_until:
                            part,damage = (("頭部",20),("軀幹",12),("腿部",8))[int(now*10)%3]
                            self.hp = max(0,self.hp-damage)
                            self.player_hit_at = now
                            self.player_hit_zone = "{} −{}".format(part,damage)
                    elif target["hp"]>0:
                        self.damage_bot(target,24,now)
                style = bot["style"]
                if style == 1:
                    side = 1 if math.sin(now*2.5+bot["lane"])>0 else -1
                    self.walk_bot(bot,x+(ty-y)*side,y-(tx-x)*side,.072,now)
                elif style == 2:
                    self.walk_bot(bot,tx,ty,.084 if distance>3.5 else 0,now)
                return
        tx = bot["lane"]
        ty = 22.5 if team==0 else 2.4
        if abs(x-tx) > .14:
            ty = y
        speed = (.048,.065,.085)[bot["style"]]
        self.walk_bot(bot,tx,ty,speed,now)

    def walk_bot(self,bot,tx,ty,speed,now):
        x,y = bot["x"],bot["y"]
        distance = math.hypot(tx-x,ty-y)
        if distance > .08:
            nx,ny = x+(tx-x)*speed/distance,y+(ty-y)*speed/distance
            if not self.blocked(nx,y):
                bot["x"]=nx
            if not self.blocked(bot["x"],ny):
                bot["y"]=ny
            step_x,step_y = bot["x"]-x,bot["y"]-y
            step = math.hypot(step_x,step_y)
            if step > 0:
                bot["facing"] = math.atan2(step_x,-step_y)
                bot["stride"] = bot.get("stride",0)+step*8
                bot["step_at"] = now

def launch(doc):
    previous = scriptcontext.sticky.get(SESSION_KEY)
    if previous:
        previous.form.Close()
    view = next((v for v in doc.Views.GetViewList(True, False)
                 if v.ActiveViewport.IsPerspectiveProjection), None)
    if view is None:
        raise RuntimeError("請先打開透視視窗。")
    original_view = doc.Views.ActiveView
    doc.Views.ActiveView = view
    game = Arena(doc,view)
    game.controls[ef.Keys.Right] = lambda: game.turn(6)
    game.controls[ef.Keys.Left] = lambda: game.turn(-6)
    game.original_view = original_view
    scriptcontext.sticky[SESSION_KEY] = game
    try:
        game.start()
        game.waiting = True
        game.update()
    except Exception:
        game.cleanup()
        raise
    return game

if __name__ == "__main__":
    Rhino.RhinoApp.InvokeOnUiThread(Action(lambda: launch(Rhino.RhinoDoc.ActiveDoc)))



