# -*- coding: utf-8 -*-
"""Run in a blank Rhino 9 for Mac document using ScriptEditor (Python 3).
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
    if spacing:
        for x,y,axis,width,density in (
            (x0,y0-.002,Vector3d.XAxis,x1-x0,1.25),
            (x0,y1+.002,Vector3d.XAxis,x1-x0,.74),
            (x0-.002,y0,Vector3d.YAxis,y1-y0,1.7),
            (x1+.002,y0,Vector3d.YAxis,y1-y0,.62),
        ):
            origin=Point3d(x*scale,y*scale,bottom*scale)
            lines.extend(face_hatch(origin,axis,z,width*scale,(top-bottom)*scale,spacing*scale*density))
            if density<.7:
                lines.extend(face_hatch(origin+axis*(width*scale),-axis,z,
                                        width*scale,(top-bottom)*scale,spacing*scale*1.12))
        lines.extend(face_hatch(Point3d(x0*scale,y0*scale,(top+.002)*scale),
                                Vector3d.XAxis,Vector3d.YAxis,
                                (x1-x0)*scale,(y1-y0)*scale,spacing*scale*2.2))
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
        # Inset cargo plate with three diagonal handling marks.
        mid=(x0+x1)*.5
        for offset in (-.14,0,.14):
            segments.append(((mid+offset-.04,y,1.78),(mid+offset+.04,y,1.87)))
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
    accent=(94,217,225) if team==0 else (246,115,96)
    pieces.extend([((-.18,-.18,.18,-.14),1.06,1.36,trim),
                   ((-.13,-.19,.04,-.17),1.25,1.29,accent),
                   ((-.16,.135,.16,.22),.90,1.32,shell),
                   ((-.10,-.15,.10,-.14),1.60,1.63,accent)])
    return [surface(box,low,high,color,scale,.11 if low==1.06 else 0) for box,low,high,color in pieces]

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
            light=normal.X*-.55+normal.Y*-.38+normal.Z*.74
            spacing=1.7 if light>.3 else .73 if light<-.3 else 1.
            hatches = Hatch.Create(outline,style.HatchIndex,style.HatchRotationRadians,
                                   max(.10*game.scale,style.HatchScale*spacing),game.doc.ModelAbsoluteTolerance)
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
            for index,(body,material,lines,edges) in enumerate(game.models[bot["team"]]):
                swing = {0:1,1:-1,3:-.65,4:.65}.get(index,0.)
                pivot = Point3d(0,0,(.8 if index<2 else 1.32)*game.scale)
                rotation = Transform.Rotation(gait*swing,Vector3d.XAxis,pivot)
                d.PushModelTransform(pose * rotation)
                try:
                    d.DrawBrepShaded(body,material)
                    for edge in edges:
                        d.DrawCurve(edge,TEAM[bot["team"]],1)
                    d.DrawLines(lines,CAD_HATCH,1)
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
                if fill==lime:
                    d.Draw2dLine(Point(xx+1,40),Point(xx+6,40),Color.FromArgb(211,251,162),1)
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
        self.form.Title = "Rhino 電脈突擊"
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
        layout.Padding = ed.Padding(0)
        layout.Spacing = ed.Size(0,3)
        self.status = ef.Label()
        compact_row(layout, self.status)
        compact_row(layout, self.button("← 左轉",lambda:self.turn(-6)),
                      self.button("W 前進",lambda:self.move(.32,0)),
                      self.button("→ 右轉",lambda:self.turn(6)))
        compact_row(layout, self.button("A 左移",lambda:self.move(0,-.32)),
                      self.button("S 後退",lambda:self.move(-.32,0)),
                      self.button("D 右移",lambda:self.move(0,.32)))
        compact_row(layout, self.button("Space 跳躍",self.jump),self.button("E 補充",self.reload),
                      self.button("R 新回合",self.restart))
        compact_row(layout, self.button("M 地圖",self.toggle_map),
                      self.button("Esc 離開",self.form.Close))
        compact_row(layout, self.button("F1 透視",lambda:self.toggle_cheat("xray")),
                      self.button("F2 強化",lambda:self.toggle_cheat("power")),
                      self.button("F3 無敵",self.activate_shield))
        compact_row(layout, self.button("1 脈衝步槍",lambda:self.switch_weapon(0)),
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
        self.round_duration=75.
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
        left = max(0,self.round_duration-(time.monotonic()-self.ready_at)) if self.elapsed is None else self.elapsed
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
            if self.hp <= 0 or not enemies or now-self.ready_at >= self.round_duration:
                winner = 1 if self.hp <= 0 else (0 if allies > enemies else 1 if enemies > allies else None)
                if winner is not None:
                    self.score[winner] += 1
                self.result = ("藍隊獲勝","紅隊獲勝")[winner] if winner is not None else "平手"
                self.round_end = now
                self.clear_input()
                self.elapsed = max(0,self.round_duration-(now-self.ready_at))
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


# Three local modes. All audio and geometry are generated by this script.
import array
import os
import subprocess
import tempfile
import wave

GAME_NAMES = ("電脈突擊", "天星武鬥", "疾風方程式", "靈界決戰")
AUDIO_SETTINGS = scriptcontext.sticky.setdefault("RhinoArcadeAudio", [[True,True] for _ in GAME_NAMES])

while len(AUDIO_SETTINGS)<len(GAME_NAMES):
    AUDIO_SETTINGS.append([True,True])

class ArcadeAudio:
    def __init__(self, mode):
        self.settings = AUDIO_SETTINGS[mode]
        self.directory = tempfile.TemporaryDirectory(prefix="rhino-arcade-")
        self.players = {}
        # Each score has its own tempo, bass progression, lead and synthesizer.
        scores = (
            (.15, "pulse", (40,40,43,38), (64,0,67,64,0,71,67,0,62,0,65,62,58,0,60,0)),
            (.17, "brass", (45,41,43,48), (69,72,76,0,77,76,72,69,71,74,79,0,76,74,72,0)),
            (.125, "saw", (42,38,45,40), (66,69,73,78,74,69,66,0,69,73,76,81,76,71,68,0)),
            (.23, "bell", (38,41,34,36), (74,0,77,0,72,0,69,0,70,0,77,0,75,72,0,67)),
        )
        beat,voice,roots,lead = scores[mode]
        music=[]
        for step,note in enumerate(lead*4):
            root=roots[(step//4)%4]
            voices=[(root+(12 if step%4==2 else 0),.115,"sine")]
            if note:
                voices.append((note,.13,voice))
            if step%2==0:
                voices.append((32 if step%4==0 else 51,.095,"drum"))
            music.append(voices)
        self.write("music",music,beat)
        effects = (
            {"fire":((95,56,38),"drum"),"hit":((55,43,30),"pulse"),"boost":((45,52,63),"saw")},
            {"fire":((49,42,32),"brass"),"hit":((61,38,27),"drum"),"boost":((48,60,72),"brass"),
             "kick":((55,46,31,23),"drum"),"blast":((65,72,79,88,56),"saw")},
            {"fire":((62,56,48),"saw"),"hit":((87,78,65,53),"saw"),"boost":((35,40,47,54,59,64),"saw"),
             "gear":((53,68),"pulse")},
            {"fire":((86,79,72),"bell"),"hit":((65,46,37),"bell"),"boost":((60,67,74,81),"bell"),
             "ultimate":((45,57,69,81,76,64,51,39),"saw")},
        )
        for name,(notes,shape) in effects[mode].items():
            self.write(name,[[(note,.30,shape)] for note in notes],.055)

    def write(self,name,steps,beat):
        rate=12000
        frames=round(rate*beat)
        samples=array.array("h")
        for voices in steps:
            tones=[(math.tau*440*2**((note-69)/12)/rate,volume,shape)
                   for note,volume,shape in voices]
            for i in range(frames):
                progress=i/frames
                fade=min(1.,i/45,(frames-1-i)/65)
                mix=0.
                for frequency,volume,shape in tones:
                    phase=frequency*i
                    fundamental=math.sin(phase)
                    if shape=="pulse":
                        value=.75*fundamental+.24*math.sin(3*phase)
                    elif shape=="brass":
                        value=.68*fundamental+.24*math.sin(2*phase)+.08*math.sin(4*phase)
                    elif shape=="saw":
                        value=.58*fundamental+.26*math.sin(2*phase)+.12*math.sin(3*phase)+.04*math.sin(4*phase)
                    elif shape=="bell":
                        value=(.7*fundamental+.3*math.sin(2.71*phase))*math.exp(-2*progress)
                    elif shape=="drum":
                        value=math.sin(phase*(1-.48*progress)+1.8*math.sin(3.37*phase))*math.exp(-6*progress)
                    else:
                        value=fundamental
                    mix+=volume*value
                samples.append(round(32767*fade*mix))
        with wave.open(os.path.join(self.directory.name,name+".wav"),"wb") as output:
            output.setparams((1,2,rate,0,"NONE","not compressed"))
            output.writeframes(samples.tobytes())

    def play(self,name):
        previous = self.players.get(name)
        if previous is not None and previous.poll() is None:
            return
        self.players[name] = subprocess.Popen(
            ["/usr/bin/afplay",os.path.join(self.directory.name,name+".wav")],
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

    def cue(self,name):
        if self.settings[0]:
            self.play(name)

    def tick(self):
        if self.settings[1]:
            self.play("music")

    def stop(self,name):
        player = self.players.pop(name,None)
        if player is not None and player.poll() is None:
            player.terminate()
            try:
                player.wait(timeout=.2)
            except subprocess.TimeoutExpired:
                player.kill()
                player.wait()

    def toggle(self,index):
        self.settings[index] = not self.settings[index]
        if index:
            self.tick() if self.settings[index] else self.stop("music")
        elif not self.settings[0]:
            for name in tuple(self.players):
                if name!="music":
                    self.stop(name)

    def close(self):
        for name in tuple(self.players):
            self.stop(name)
        self.directory.cleanup()


def compact_row(layout, *controls):
    for start in range(0,len(controls),2):
        row=ef.StackLayout()
        row.Orientation=ef.Orientation.Horizontal
        row.Spacing=2
        for control in controls[start:start+2]:
            row.Items.Add(ef.StackLayoutItem(control,False))
        layout.AddRow(row,None)


class ArcadeControls:
    def button(self,caption,action):
        button=super().button(caption,action)
        button.Font=ed.Font(ed.SystemFont.Default,11)
        button.Size=ed.Size(82,21)
        return button

    def install_menu(self):
        self.audio = ArcadeAudio(self.mode)
        menu = ef.DynamicLayout()
        menu.Padding = ed.Padding(4)
        menu.Spacing = ed.Size(0,2)
        self.start_button=self.button("開始遊戲",self.begin)
        menu.AddRow(self.start_button)
        for i,name in enumerate(GAME_NAMES):
            button=self.button(name,lambda mode=i: self.switch_game(mode))
            menu.AddRow(button)
        labels = [self.button("",lambda j=i:self.toggle_audio(j)) for i in range(2)]
        self.audio_buttons = labels
        compact_row(menu, *labels)
        controls = self.form.Content
        self.form.Content = None
        compact_row(menu, controls)
        self.form.Content = menu
        self.refresh_audio_controls()

    def switch_game(self,mode):
        if mode==self.mode:
            return
        doc=self.doc
        self.form.Close()
        # Let Rhino finish removing the Layout tab before activating a model view.
        ef.Application.Instance.AsyncInvoke(Action(lambda: launch(doc,mode)))

    def refresh_audio_controls(self):
        for label,name,on in zip(self.audio_buttons,("音效","配樂"),self.audio.settings):
            label.Text = name+("：開" if on else "：關")

    def toggle_audio(self,index):
        self.audio.toggle(index)
        self.refresh_audio_controls()

    def cleanup(self,sender=None,args=None):
        if hasattr(self,"audio") and not self.closed:
            self.audio.close()
        super().cleanup(sender,args)


class ArcadeArena(ArcadeControls,Arena):
    mode = 0

    def __init__(self,doc,view):
        super().__init__(doc,view)
        self.install_menu()

    def tick(self,*args):
        self.audio.tick()
        super().tick(*args)

    def tag(self):
        last = self.shot_at
        super().tag()
        if self.shot_at != last:
            self.audio.cue("hit" if self.shot_feedback else "fire")


class ArcadeView(Rhino.Display.DisplayConduit):
    def __init__(self,game):
        super().__init__()
        self.game = game

    def PostDrawObjects(self,e):
        if self.game.mode==1 and e.Viewport.Id == self.game.viewport.Id:
            self.game.draw_fighters(e.Display)

    def CalculateBoundingBox(self,e):
        if e.Viewport.Id==self.game.viewport.Id:
            sc=self.game.scale
            e.IncludeBoundingBox(BoundingBox(Point3d(-38*sc,-15*sc,-sc),Point3d(38*sc,22*sc,13*sc)))

    def DrawForeground(self,e):
        if self.game.mode==3:
            page=self.game.page
            if page is not None and e.Viewport.Id==page.MainViewport.Id:
                for detail in page.GetDetailViews():
                    role=self.game.detail_roles.get(detail.Viewport.Id)
                    if role is not None:
                        self.game.draw_spirit(e.Display,detail.Viewport.Bounds,role)
            return
        if e.Viewport.Id != self.game.viewport.Id:
            return
        d=e.Display
        w,h=d.FrameSize.Width,d.FrameSize.Height
        if w<190 or h<140:
            return
        g=self.game
        if g.mode==2:
            g.draw_race(d,w,h)
        g.draw_hud(d,w,h)


class ArcadeMode(ArcadeControls,Exhibit):
    def __init__(self,doc,view,mode):
        self.mode = mode
        super().__init__(doc,view)
        self.overlay = ArcadeView(self)
        self.form.Title = GAME_NAMES[mode]
        self.keys=set()
        self.status=ef.Label()
        layout=ef.DynamicLayout()
        layout.Spacing=ed.Size(0,3)
        compact_row(layout, self.status)
        if mode==1:
            compact_row(layout, self.button("Z 拳",self.strike),self.button("X 腳",lambda:self.strike(True)))
            compact_row(layout,self.button("E 氣彈",self.fire),self.button("Q 升降",self.hop))
            controls_hint=ef.Label()
            controls_hint.Text="S 蹲下　Space 跳躍\nC 蓄氣　V 防禦"
            compact_row(layout, controls_hint)
            self.stage = self.make_courtyard()
            self.fighter_models = [self.make_fighter(False),self.make_fighter(True)]
        elif mode==3:
            self.page=None
            self.detail_roles={}
            self.sprite_sources=[]
            self.spirit_portraits=[self.make_spirit_portrait(enemy) for enemy in (False,True)]
            self.spirit_falls=[self.make_spirit_portrait(True,angle) for angle in (18,36,54,72,90)]
            compact_row(layout, self.button("Z 靈矢",self.spirit_shot),self.button("X 結界",self.spirit_guard),
                        self.button("V 大絕招",self.spirit_ultimate))
        else:
            self.sprite_sources=[]
            self.race_sprites=[self.make_race_sprite(False),self.make_race_sprite(True)]
            compact_row(layout, self.button("E 推進",self.boost),self.button("Q 模式",self.race_gear),
                          self.button("Tab 視角",self.race_view))
        compact_row(layout, self.button("R 重來",self.restart),
                      self.button("Esc 離開",self.form.Close))
        self.form.Content=layout
        self.install_menu()

    def start(self):
        if self.mode==3:
            self.setup_spirit_page()
        super().start()
        self.waiting=True
        self.status.Text=self.message()
        if self.mode==3:
            self.activate_spirit_page()
        else:
            self.view.Redraw()
        from AppKit import NSEvent,NSEventMask,LocalEventHandler,NSApplication
        self.application=NSApplication.SharedApplication
        self.native_handler=LocalEventHandler(self.native_key)
        self.monitor=NSEvent.AddLocalMonitorForEventsMatchingMask(
            NSEventMask.KeyDown|NSEventMask.KeyUp,self.native_handler)

    def cleanup(self,sender=None,args=None):
        if getattr(self,"monitor",None) is not None:
            from AppKit import NSEvent
            NSEvent.RemoveMonitor(self.monitor)
            self.monitor=None
        if self.mode==3 and self.page is not None:
            self.overlay.Enabled=False
            self.doc.Views.ActiveView=self.view
            self.page.Close()
            self.page=None
            self.doc.Views.ActiveView=self.original_view or self.view
        super().cleanup(sender,args)

    def on_key(self,sender,e):
        pass

    def native_key(self,event):
        from AppKit import NSEventModifierMask,NSEventType
        if self.closed or event.ModifierFlags & (NSEventModifierMask.CommandKeyMask|NSEventModifierMask.ControlKeyMask):
            return event
        key=int(event.KeyCode)
        down=event.Type==NSEventType.KeyDown
        if self.mode==3:
            actions={36:self.begin,15:self.restart,53:self.form.Close,6:self.spirit_shot,7:self.spirit_guard,9:self.spirit_ultimate}
            if key==8:
                (self.keys.add if down else self.keys.discard)(key)
            elif key in actions:
                if down and not event.IsARepeat: actions[key]()
            else:
                return event
            return None
        if key in (0,1,2,13,123,124,125,126) or (self.mode==1 and key in (8,9)):
            (self.keys.add if down else self.keys.discard)(key)
        else:
            actions={36:self.begin,15:self.restart,53:self.form.Close,14:self.boost}
            if self.mode==1:
                actions.update({49:self.jump_fighter,6:self.strike,7:lambda:self.strike(True),
                                14:self.fire,12:self.hop})
            else:
                actions.update({12:self.race_gear,48:self.race_view})
            if key not in actions:
                return event
            if down and not event.IsARepeat:
                actions[key]()
        return None

    def restart(self):
        self.keys.clear()
        self.waiting=False
        self.result=""
        self.last_tick=time.monotonic()
        self.hp=self.enemy_hp=100
        self.mx,self.my,self.ex,self.ey=-4.,0.,4.,0.
        self.combo=0
        self.last_combo_hit=-100.
        self.attack_pose=0
        self.attack_name=""
        self.jump_speed=0.
        self.steer_offset=0.
        self.race_impact=-100.
        self.impact_side=1.
        self.last_strike=-100.
        self.enemy_hit_until=0.
        self.charge=45. if self.mode==1 else 100.
        self.last_fire=self.last_enemy=-100.
        self.beam_until=self.boost_until=self.hop_at=0.
        self.distance=self.speed=self.lateral=self.race_time=0.
        self.position=4
        self.race_distance=1800
        self.lap_times=[]
        self.fighter_ko_at=None
        self.aero=False
        self.overhead=False
        self.airborne=False
        self.altitude=0.
        self.enemy_altitude=0.
        self.enemy_beam=0.
        self.enemy_cast=-100.
        self.clash_until=0.
        self.last_guard=-100.
        self.scrape_until=0.
        self.rivals=[[30.,-.58,26.5],[55.,.5,26.2],[88.,.04,25.9]]
        if self.mode==3:
            self.charge=35.
            self.rival_energy=0.
            self.flash=[0.,0.]
            self.ultimate_started=None
            self.ultimate_hit=False
            self.enemy_fall_at=None
            self.note="凝聚靈力，觀察對手的讀條"
            self.page.Redraw()
        self.camera()
        self.status.Text=self.message()
        self.view.Redraw()

    def begin(self):
        if self.waiting or self.result:
            self.restart()

    def message(self):
        if self.waiting:
            return "按 Enter 開始"
        if self.result:
            return self.result+"  /  R 再玩"
        if self.mode==1:
            return "A/D 移動"
        if self.mode==3:
            return "按住 C 蓄力"
        return "W/S 油門與煞車　A/D 轉向"

    def camera(self):
        u=self.scale
        if self.mode==1:
            center=(self.mx+self.ex)*.5
            span=abs(self.mx-self.ex)
            eye=Point3d(center*u,-(11+span*.72)*u,4.5*u)
            aim=Point3d(center*u,0,1.45*u)
            self.viewport.SetCameraLocations(aim,eye)
            self.viewport.CameraUp=Vector3d.ZAxis

    def tick(self,*args):
        self.audio.tick()
        now=time.monotonic()
        dt=min(.08,now-self.last_tick)
        self.last_tick=now
        if self.mode==3:
            size=self.page.MainViewport.Size
            frame=(size.Width,size.Height)
            if min(frame)>0 and frame!=self.spirit_fit_frame:
                self.fit_spirit_page(frame)
        if self.waiting or self.result:
            if self.mode==1 and self.fighter_ko_at is not None and now-self.fighter_ko_at<.85:
                self.view.Redraw()
            if self.mode==3 and self.enemy_fall_at is not None and now-self.enemy_fall_at<.65:
                self.page.Redraw()
            return
        if not self.application.Active:
            self.keys.clear()
        if self.mode==3:
            self.step_spirit(dt,now)
            self.page.Redraw()
        elif self.mode==1:
            self.step_fight(dt,now)
        else:
            self.step_race(dt,now)
        self.status.Text=self.message()
        self.view.Redraw()

    def setup_spirit_page(self):
        self.spirit_fit_frame=None
        self.page=self.doc.Views.AddPageView("靈界決戰",320,160)
        projection=Rhino.Display.DefinedViewportProjection.Top
        for role,(name,x,y,X,Y) in enumerate((
                ("霜羽",1,50,159.5,159),("燼角",160.5,50,319,159),
                ("戰報與靈力",1,1,319,49))):
            detail=self.page.AddDetailView(name,Point2d(x,y),Point2d(X,Y),projection)
            self.detail_roles[detail.Viewport.Id]=role
        self.activate_spirit_page()

    def fit_spirit_page(self,frame):
        viewport=self.page.MainViewport
        # Compensate for Rhino's default ZoomBoundingBox padding.
        viewport.ZoomBoundingBox(BoundingBox(Point3d(12,6,0),Point3d(308,154,.01)))
        self.spirit_fit_frame=frame
        self.page.Redraw()

    def activate_spirit_page(self):
        self.doc.Views.ActiveView=self.page
        self.page.SetPageAsActive()
        self.page.Redraw()

    def spirit_shot(self):
        if self.waiting or self.result or self.ultimate_started is not None: return
        if self.charge<22:
            self.note="靈力不足　按住 C 蓄力"
            return
        power=int(self.charge*.45)
        self.charge=0.
        self.enemy_hp=max(0,self.enemy_hp-power)
        self.flash[1]=time.monotonic()+.36
        self.note="靈矢命中　對手體力 −{}".format(power)
        self.audio.cue("fire")
        if not self.enemy_hp:
            self.enemy_fall_at=time.monotonic()
            self.result="霜羽勝利"

    def spirit_guard(self):
        if self.waiting or self.result or self.ultimate_started is not None or self.charge<10: return
        self.charge-=10
        self.last_guard=time.monotonic()
        self.note="結界展開"
        self.audio.cue("boost")

    def spirit_ultimate(self):
        if self.waiting or self.result or self.ultimate_started is not None:
            return
        if self.charge<100:
            self.note="靈力集滿才能發動大絕招"
            return
        self.charge=0.
        self.ultimate_started=time.monotonic()
        self.ultimate_hit=False
        self.note="奧義・裂空雷潮"
        self.audio.cue("boost")

    def step_spirit(self,dt,now):
        if self.ultimate_started is not None:
            elapsed=now-self.ultimate_started
            if elapsed>=1.05 and not self.ultimate_hit:
                self.ultimate_hit=True
                damage=min(64,self.enemy_hp)
                self.enemy_hp-=damage
                if not self.enemy_hp: self.enemy_fall_at=now
                self.flash[1]=now+.42
                self.note="裂空雷潮命中　對手體力 −{}".format(damage)
                self.audio.cue("ultimate")
            if elapsed>=1.90:
                self.ultimate_started=None
                if not self.enemy_hp:
                    self.result="霜羽勝利"
            return
        self.charge=min(100.,self.charge+dt*(39 if 8 in self.keys else 8))
        self.rival_energy+=dt*30
        if self.rival_energy>=100:
            self.rival_energy=0.
            guarded=now-self.last_guard<.85
            self.hp=max(0,self.hp-(2 if guarded else 18))
            self.flash[0]=now+.32
            self.note="結界擋下重擊" if guarded else "對手釋放焰印　我方體力 −18"
            self.audio.cue("hit")
            if not self.hp: self.result="燼角勝利"

    def make_spirit_portrait(self,enemy,angle=0):
        from System.Drawing import Bitmap, Graphics, SolidBrush
        bitmap=Bitmap(264,228)
        graphics=Graphics.FromImage(bitmap)
        if angle:
            graphics.TranslateTransform(132.,114.)
            graphics.RotateTransform(float(angle))
            graphics.ScaleTransform(.58,.58)
            graphics.TranslateTransform(-132.,-175.)
        shadow,base,light,trim=(("#442245","#a43f68","#ed7690","#ffd18d") if enemy else
                               ("#16324c","#267b97","#69c1cb","#d4ffef"))
        def facet(color,*points):
            brush=SolidBrush(Color.FromArgb(int(color[1:3],16),int(color[3:5],16),int(color[5:7],16)))
            try:
                graphics.FillPolygon(brush,Array[Point]([Point(x*3,y*3) for x,y in points]))
            finally:
                brush.Dispose()
        ink="#101629"
        facet(ink,(1,76),(3,64),(15,54),(32,49),(31,39),(24,30),(22,13),(35,17),(46,9),(58,13),
              (70,5),(70,25),(67,41),(59,49),(76,54),(85,63),(88,76))
        facet(shadow,(5,76),(8,64),(22,56),(35,53),(47,60),(62,51),(77,57),(84,69),(85,76))
        facet(base,(8,76),(10,65),(22,57),(37,57),(48,66),(63,54),(74,57),(67,70),(61,76))
        facet(light,(8,66),(21,57),(30,56),(26,62),(15,64),(11,70))
        facet(trim,(25,74),(33,59),(38,60),(32,76))
        facet(ink,(28,35),(27,25),(36,18),(51,14),(64,21),(66,42),(57,53),(43,55),(34,49))
        facet(base,(30,31),(30,24),(39,18),(52,17),(63,23),(63,34),(55,30),(44,33))
        facet(light,(31,25),(40,19),(51,18),(56,22),(44,22),(37,28))
        facet(shadow,(32,36),(43,40),(58,33),(64,38),(60,46),(53,51),(40,50),(34,45))
        facet(ink,(32,32),(43,34),(61,29),(63,37),(51,43),(36,41))
        facet(trim,(36,35),(44,36),(45,38),(38,38))
        facet(trim,(49,36),(60,32),(59,35),(50,39))
        facet(base,(43,43),(49,41),(56,43),(52,48),(44,48))
        for x,y in ((38,45),(40,47),(57,41),(56,45),(17,67),(19,69),(72,64),(70,67)):
            facet(light,(x,y),(x+2,y-1),(x+3,y),(x+1,y+1))
        if enemy:
            facet(base,(28,30),(20,24),(15,12),(17,3),(23,13),(32,18),(37,24))
            facet(trim,(16,6),(22,14),(26,17),(23,19),(18,15))
            facet(base,(59,25),(62,15),(72,2),(73,15),(68,27))
            facet(trim,(65,13),(71,4),(70,13),(67,17))
        else:
            facet(base,(27,30),(21,22),(25,13),(33,20),(43,12),(54,9),(63,13),(56,17),(40,22))
            facet(light,(28,23),(39,16),(56,11),(59,13),(44,17),(35,22))
            facet(trim,(56,52),(70,53),(78,57),(73,59),(60,57))
        if angle:
            facet(ink,(17,63),(26,66),(21,87),(13,92),(8,87),(12,75))
            facet(base,(16,67),(22,69),(19,83),(13,87),(12,82))
            facet(ink,(64,65),(76,60),(84,78),(83,87),(76,90),(71,83))
            facet(light,(73,66),(78,72),(81,81),(77,85),(72,77))
            facet(ink,(21,70),(64,70),(65,87),(61,101),(64,112),(67,118),(51,118),
                  (47,105),(47,92),(42,92),(40,104),(38,118),(22,118),(22,112),(27,100),(25,90))
            facet(shadow,(24,73),(62,73),(62,85),(59,99),(62,112),(53,112),
                  (49,102),(49,88),(41,87),(36,104),(32,113),(24,113),(29,100),(28,86))
            facet(base,(27,85),(40,85),(35,96),(30,103),(29,94))
            facet(base,(50,86),(61,82),(58,99),(61,105),(54,103))
            facet(trim,(25,74),(62,74),(63,79),(25,79))
            facet(light,(27,108),(32,108),(30,113),(24,113))
            facet(light,(53,107),(59,105),(60,112),(54,112))
        graphics.Dispose()
        sprite=Rhino.Display.DisplayBitmap(bitmap)
        self.sprite_sources.append(bitmap)
        return sprite

    def draw_spirit_emblem(self,d,x,y,scale,enemy,bright=False):
        # Fixed 9 x 9 cells share a transparent canvas and center anchor.
        frost=("....+....","...+#+...","..+#*#+..",".+##*##+.","+**@@@**+",
               ".+##*##+.","..+#*#+..","...+#+...","....+....")
        ember=(".....+...","....+#+..","..+.+*+..","..+##*#+.",".+##*##+.",
               ".+#*@*##+",".+#@@@#+.","..+###.+.","...+++...")
        accent=TEAM[int(enemy)]
        palette={"+":INK,"#":Color.FromArgb(129,47,91) if enemy else Color.FromArgb(35,99,135),
                 "*":accent,"@":Color.White if bright else CAD_LINE}
        for row,line in enumerate(ember if enemy else frost):
            for column,key in enumerate(line):
                if key!=".":
                    fill=palette[key]
                    d.Draw2dRectangle(Rectangle(x+column*scale,y+row*scale,scale,scale),fill,0,fill)

    def draw_spirit(self,d,b,role):
        w,h=b.Width,b.Height
        if w<40 or h<25: return
        def box(x,y,width,height,color):
            d.Draw2dRectangle(Rectangle(b.X+int(w*x),b.Y+int(h*y),max(1,int(w*width)),max(1,int(h*height))),color,0,color)
        def label(value,x,y,size,color):
            d.Draw2dText(value,color,Point2d(b.X+w*x,b.Y+h*y),False,max(10,int(size)))
        now=time.monotonic()
        blue,red=TEAM[0],TEAM[1]
        ultimate=None if self.ultimate_started is None else now-self.ultimate_started
        if role==2:
            box(0,0,1,1,CAD_PANEL)
            tile=max(2,h//32)
            for x,col in ((.04,blue),(.53,red)):
                for i in range(5):
                    box(x+i*.012,.91,.006,.024,col)
            if ultimate is not None:
                box(0,0,1,.072,blue)
                box(0,.94,1,.035,blue)
            label(self.result or ("靈界決戰　／　Enter 開始" if self.waiting else self.note),.04,.12,min(w*.037,h*.26),Color.White)
            for x,value,col,name in ((.04,self.charge,blue,"霜羽　靈力"),(.53,self.rival_energy,red,"燼角　詠唱")):
                enemy=x>.5
                ready=value>=100 and not enemy and not self.waiting
                self.draw_spirit_emblem(d,b.X+int(w*x),b.Y+int(h*.43),tile,enemy,ready)
                label(name+"  %02d"%int(value),x+tile*11/w,.48,h*.15,col)
                if ready:
                    label("V 大絕招",x+.28,.48,h*.115,CAD_HUD)
                box(x,.74,.42,.09,CAD_HATCH)
                box(x,.74,.42*value/100,.09,col)
                if value>=1:
                    box(x,.74,.42*value/100,.015,Color.White)
                for tick in range(1,10):
                    box(x+tick*.042,.74,.002,.09,CAD_PANEL)
            box(.485,.15,.002,.67,CAD_HATCH)
            return
        enemy=role==1
        col=red if enemy else blue
        hit=now<self.flash[role]
        box(0,0,1,1,INK if ultimate is not None else (CAD_PANEL if enemy else CAD_SKY))
        for i in range(15):
            ridge=.39+.09*math.sin(i*.92+role)
            box(i/15,ridge,.069,1-ridge,Color.FromArgb(31,24,53) if ultimate is not None else Color.FromArgb(55,47,76))
        box(0,.83,1,.17,INK)
        for i in range(16):
            box((i*.067+.013)%1,.21+((i*17)%21)*.006,.003,.006,CAD_HATCH)
        for i in range(12):
            x=(i+.5)/12
            d.Draw2dLine(Point(b.X+int(w*x),b.Y+int(h*.84)),
                         Point(b.X+int(w*(.5+(x-.5)*1.10)),b.Y+h-1),
                         Color.FromArgb(44,62,80),1)
        for y in (.85,.90,.98):
            box(0,y,1,.005,Color.FromArgb(64,89,110))
        # Original masked duelists, drawn on a shared square-pixel grid.
        pixel=min(w/28,h/22)
        ox=.5+(.025*math.sin(now*65) if hit else 0)
        oy=.96
        def pixels(x,y,a,c,color):
            box(ox+x*pixel/w,oy+y*pixel/h,a*pixel/w,c*pixel/h,color)
        portrait_width=int(pixel*22)
        portrait_height=int(pixel*19)
        portrait=self.spirit_portraits[role]
        if enemy and self.enemy_fall_at is not None:
            fall=max(0.,min(1.,(now-self.enemy_fall_at)/.55))
            portrait=self.spirit_falls[min(4,int(fall*5))]
            ox+=fall*.11
            oy+=fall*.045
            if fall>.9: label("Ｋ．Ｏ．",.63,.26,h*.12,CAD_HUD)
        d.DrawBitmap(portrait,
                     b.X+int(w*ox)-portrait_width//2,
                     b.Y+int(h*oy)-portrait_height,
                     portrait_width,portrait_height)
        if ultimate is not None:
            self.draw_spirit_ultimate(d,b,role,ultimate)
        energy=self.rival_energy if enemy else self.charge
        for i in range(int(energy/8)):
            t=(now*.65+i*.127)%1
            pixels((-1 if i%2 else 1)*(7+math.sin(i+t*5)), -1-t*12,.36,.85,col)
        if self.flash[1]>now and not enemy:
            flight=1-max(0,min(1,(self.flash[1]-now)/.36))
            for i in range(5):
                pixels(2+flight*8-i*.8,-6.7,.9,.42,CAD_LINE if i<2 else blue)
        if enemy and self.rival_energy>76:
            pulse=1+.4*math.sin(now*16)
            pixels(-7-pulse,-6-pulse,2*pulse,2*pulse,CAD_HUD)
            pixels(-7.45,-6.45,.9,.9,Color.White)
        for i in range(5):
            pixels(-7+i*.65,-.9-i*.34,1.5,.28,CAD_PANEL)
            pixels(4+i*.47,-.8-i*.27,1.5,.28,CAD_PANEL)
        if hit:
            for i in range(8):
                t=i*math.tau/8
                pixels(math.cos(t)*7,-8+math.sin(t)*5,1.4,.55,CAD_HUD)
            pixels(-4,-9,8,1,Color.White)
        if not enemy and now-self.last_guard<.85:
            for i in range(12):
                t=i*math.tau/12
                pixels(8*math.cos(t),-7+7*math.sin(t),1,1,blue)
        hp=self.enemy_hp if enemy else self.hp
        label(("燼角" if enemy else "霜羽")+"   %03d"%hp,.05,.04,h*.078,Color.White)
        box(.05,.16,.90,.034,CAD_HATCH)
        box(.05,.16,.90*hp/100,.034,col)

    def draw_spirit_ultimate(self,d,b,role,elapsed):
        w,h=b.Width,b.Height
        violet=Color.FromArgb(112,63,193)
        cyan=Color.FromArgb(101,223,255)
        def point(x,y):
            return Point(b.X+round(x*w),b.Y+round(y*h))
        def stroke(x,y,X,Y,color,width):
            d.Draw2dLine(point(x,y),point(X,Y),color,max(1,round(width*h)))
        for i in range(12):
            y=(i*.087+elapsed*.73)%1
            x=((i*7)%13)*.025
            stroke(x,y,x+.20,y-.019,violet,.007)
            stroke(1-x,y,1-x-.20,y-.019,cyan,.004)
        if elapsed<.55:
            if role==0:
                radius=.035+.11*elapsed/.55
                for i in range(12):
                    a=i*math.tau/12+elapsed*9
                    c,s=math.cos(a),math.sin(a)
                    stroke(.65+c*radius,.63+s*radius,.65+c*radius*.58,.63+s*radius*.58,cyan,.012)
            return
        progress=min(1.,(elapsed-.55)/.72)
        start=.58 if role==0 else 0.
        end=min(1.,.58+progress*1.10) if role==0 else max(0.,progress*1.65-.63)
        if end<=start:
            return
        width=(.15+.037*math.sin(elapsed*21))*max(.18,min(1.,(1.91-elapsed)*3))
        stroke(start,.63,end,.63,violet,width)
        stroke(start,.63,end,.63,cyan,width*.60)
        stroke(start,.63,end,.63,Color.White,width*.24)
        for i in range(10):
            x=start+(end-start)*i/10
            y=.63+.10*math.sin(i*1.8-elapsed*22)
            stroke(x,y,min(end,x+.048),.63,cyan,.012)
        if role==1 and 1.05<=elapsed<1.45:
            for i in range(14):
                a=i*math.tau/14
                radius=(elapsed-.98)*.66
                stroke(.50,.64,.50+math.cos(a)*radius,.64+math.sin(a)*radius,Color.White,.009)

    def boost(self):
        cost=23 if self.mode==1 else 30
        now=time.monotonic()
        if not self.waiting and not self.result and now>=self.boost_until and self.charge>=cost:
            self.charge-=cost
            self.boost_until=now+(.32 if self.mode==1 else 1.45)
            self.audio.cue("boost")

    def hop(self):
        if not self.waiting and not self.result:
            self.airborne=not self.airborne
            self.audio.cue("boost")

    def hop_height(self,now):
        return self.altitude

    def jump_fighter(self):
        if not self.waiting and not self.result and not self.airborne and self.altitude<.05:
            self.jump_speed=8.6
            self.audio.cue("boost")

    def stance(self):
        if self.altitude>.12 or self.jump_speed>0: return 2
        return int(bool(self.keys & {1,125}))

    def strike(self,kick=False):
        now=time.monotonic()
        if self.waiting or self.result or now-self.last_strike<(.38 if kick else .23):
            return
        pose=self.stance()
        names=(("直拳","迴旋踢"),("低位刺拳","掃堂腿"),("空中俯衝拳","飛身踢"))
        reach=((2.19,2.55),(2.10,2.65),(2.35,2.85))
        power=((9,14),(8,13),(13,17))
        self.last_strike=now
        self.last_kick=kick
        self.attack_pose=pose
        self.attack_name=names[pose][kick]
        target_height=self.enemy_altitude+1
        contact_height=self.altitude+(.45 if pose==1 else .58 if pose==2 else 1.)
        if abs(self.ex-self.mx)<reach[pose][kick] and abs(contact_height-target_height)<(1.1 if pose==2 else .85):
            self.combo=self.combo+1 if now-self.last_combo_hit<.85 else 1
            self.last_combo_hit=now
            self.damage_enemy(power[pose][kick]+min(self.combo,4)*2,now)
        else:
            self.combo=0
        self.audio.cue("kick" if kick else "fire")

    def damage_enemy(self,damage,now):
        self.enemy_hp=max(0,self.enemy_hp-damage)
        self.enemy_hit_until=now+.22
        self.audio.cue("hit")
        if not self.enemy_hp:
            self.fighter_ko_at=now
            self.result="格鬥勝利"

    def fire(self):
        now=time.monotonic()
        if self.waiting or self.result or now-self.last_fire<.6 or self.charge<23:
            return
        self.last_fire=now
        self.charge-=23
        self.beam_until=now+.44
        self.audio.cue("blast")

    def step_fight(self,dt,now):
        motion=int(bool(self.keys & {2,124}))-int(bool(self.keys & {0,123}))
        gap=1.95
        candidate=max(-11,min(11,self.mx+motion*(3.1 if self.stance()==1 else 6.5)*dt))
        if self.mx<=self.ex:
            self.mx=min(candidate,self.ex-gap)
        else:
            self.mx=max(candidate,self.ex+gap)
        if 8 in self.keys:
            self.charge=min(100,self.charge+dt*33)
        target_height=2.6 if self.airborne else 0.
        if self.airborne:
            self.jump_speed=0.
            self.altitude+=max(-dt*7,min(dt*7,target_height-self.altitude))
        else:
            self.altitude=max(0.,self.altitude+self.jump_speed*dt)
            self.jump_speed=self.jump_speed-19*dt if self.altitude>0 else 0.
        distance=abs(self.ex-self.mx)
        enemy_height=target_height if math.sin(now*1.4)>.08 else 0.
        self.enemy_altitude+=max(-dt*3,min(dt*3,enemy_height-self.enemy_altitude))
        if distance>3 and now-self.enemy_cast>3.3:
            self.enemy_cast=now
            self.enemy_beam=now+.65
        if self.beam_until and self.enemy_beam and now>=max(self.last_fire,self.enemy_cast)+.22:
            self.beam_until=self.enemy_beam=0
            self.clash_until=now+.38
            self.audio.cue("hit")
        if self.beam_until and now>=self.beam_until:
            self.beam_until=0
            if abs(self.altitude-self.enemy_altitude)<1.15:
                self.damage_enemy(27,now)
                if self.result:
                    return
        enemy_attack=self.enemy_beam and now>=self.enemy_beam
        if enemy_attack:
            self.enemy_beam=0
        if (distance<2.25 or enemy_attack) and now-self.last_enemy>.9 and abs(self.altitude-self.enemy_altitude)<1.0:
            direction=(self.ex>self.mx)
            away=bool(self.keys & ({0,123} if direction else {2,124}))
            self.last_enemy=now
            self.hp=max(0,self.hp-(3 if away or 9 in self.keys else 6 if self.stance()==1 and not enemy_attack else 12))
            self.audio.cue("hit")
            if not self.hp:
                self.fighter_ko_at=now
                self.result="格鬥敗北"
        if distance>gap and now>=self.enemy_hit_until:
            self.ex+=math.copysign(min(distance-gap,dt*2.55),self.mx-self.ex)
        self.camera()

    def make_fighter(self,enemy):
        suit=(190,84,82) if enemy else (53,141,151)
        trim=(243,184,112) if enemy else (156,232,217)
        face=(235,182,144)
        parts=[
            ((-.38,-.20,-.08,.20),0,.92,suit),
            ((.08,-.20,.38,.20),0,.92,suit),
            ((-.42,-.24,.42,.24),.88,1.62,suit),
            ((-.42,-.25,.42,.25),.91,1.06,trim),
            ((-.24,-.20,.24,.20),1.62,2.08,face),
            ((-.28,-.21,.28,.21),1.97,2.15,trim),
            ((-.65,-.16,-.41,.16),1.01,1.58,face),
            ((.41,-.16,.65,.16),1.01,1.58,face),
            ((-.66,-.18,-.41,.18),.94,1.12,trim),
            ((.41,-.18,.66,.18),.94,1.12,trim),
        ]
        dark=(57,37,62) if enemy else (30,53,76)
        for side in (-1,1):
            center=side*.24
            parts.append(((center-.17,-.27,center+.17,.22),.02,.31,dark))
            parts.append(((center-.15,-.23,center+.15,.21),.32,.40,trim))
        if enemy:
            # Tall collar and stepped pauldrons give the rival a top-heavy silhouette.
            parts.append(((-.32,-.23,.32,.24),1.57,1.73,dark))
            for center in (-.54,.54):
                parts.append(((center-.18,-.22,center+.18,.22),1.43,1.62,suit))
                parts.append(((center-.12,-.19,center+.12,.19),1.62,1.70,trim))
        else:
            parts.extend([((-.49,-.27,-.17,.26),1.39,1.65,dark),
                          ((-.46,-.28,-.20,.27),1.53,1.60,trim),
                          ((.16,-.27,.30,.26),1.06,1.57,dark),
                          ((.18,-.29,.28,-.25),1.35,1.47,trim)])
        return [surface(box,low,high,color,self.scale,0) for box,low,high,color in parts]

    def make_courtyard(self):
        parts=[]
        def block(x,y,width,depth,base,top,color,hatch=0):
            parts.append(surface((x,y,x+width,y+depth),base,top,color,self.scale,hatch))
        stone=(190,166,132)
        timber=(117,67,44)
        block(-25,-10,50,22,-.55,-.04,stone)
        block(-25,9,50,2,-.1,2.7,(185,152,105))
        for x in range(-24,25,4):
            block(x,8.8,.24,2.4,-.1,2.9,timber)
        for tier in range(6):
            block(-25,8.3+tier*.37,50,5-tier*.65,2.72+tier*.18,2.9+tier*.18,
                  (170+tier*6,85+tier*5,46),.48)
        for x in (-3.4,2.8):
            block(x,6.8,.6,1.1,0,4.55,timber)
            block(x-.16,6.64,.92,1.42,0,.46,stone)
        for tier in range(5):
            block(-4.45+tier*.22,6.2+tier*.18,8.9-tier*.44,2.7-tier*.34,
                  4.4+tier*.2,4.6+tier*.2,(117+tier*12,65+tier*8,47),.34)
        for x in (-6.5,-2.45,2.45,6.5):
            block(x-.04,6.6,.08,.08,3.03,4.42,timber)
            block(x-.23,6.43,.46,.40,2.60,3.12,(198,90,58))
            for z in (2.58,2.83,3.10):
                block(x-.26,6.39,.52,.48,z,z+.06,(76,57,57))
            block(x-.035,6.57,.07,.08,2.36,2.60,(220,166,74))
        block(-1.65,6.62,3.3,.22,3.45,4.28,(70,91,91))
        for x in (-.8,0,.8):
            block(x-.15,6.53,.3,.12,3.72,4.02,(239,187,91))
        return parts

    def draw_fighters(self,d):
        u=self.scale
        now=time.monotonic()
        def p(x,y,z=0):
            return Point3d(x*u,y*u,z*u)
        for body,material,lines,_ in self.stage:
            d.DrawBrepShaded(body,material)
            d.DrawLines(lines,Color.FromArgb(112,65,43),1)
        grout=Color.FromArgb(139,118,99)
        for row in range(-4,5):
            y=row*2
            d.DrawLine(Line(p(-24,y),p(24,y)),grout,1)
            for x in range(-24+2*(row%2),24,4):
                d.DrawLine(Line(p(x,y),p(x,y+2)),grout,1)
        for x,y,model,color in ((self.mx,self.my,0,TEAM[0]),(self.ex,self.ey,1,TEAM[1])):
            height=self.altitude if model==0 else self.enemy_altitude
            footprint=.48/(1+.18*height)
            for stripe in range(-3,4):
                half=footprint*math.sqrt(1-(stripe/4)**2)
                d.DrawLine(Line(p(x-half,y+stripe*.045,.012),p(x+half,y+stripe*.045,.012)),grout,2)
            target=self.ex if model==0 else self.mx
            angle=math.copysign(.42,target-x)
            if model==1 and now<self.enemy_hit_until:
                angle=-angle
            elif model==0 and now-self.last_strike<.15:
                x+=math.copysign(.19 if self.last_kick else .12,target-x)
            pose=Transform.Translation(Vector3d(x*u,y*u,height*u))*Transform.Rotation(angle,Vector3d.ZAxis,Point3d.Origin)
            if self.fighter_ko_at is not None and (self.hp if model==0 else self.enemy_hp)==0:
                fall=min(1.,max(0.,(now-self.fighter_ko_at)/.72))
                pose=Transform.Translation(0,0,-height*u*fall)*pose*Transform.Rotation(
                    -math.copysign(math.pi*.49,target-x)*fall,Vector3d.YAxis,Point3d.Origin)
            crouch=model==0 and self.stance()==1
            attack=model==0 and now-self.last_strike<.24
            side=1 if target>x else -1
            limb=(1,13,14) if side>0 else (0,11,12)
            if not getattr(self,"last_kick",False):
                limb=(7,9) if side>0 else (6,8)
            for index,(body,material,_,edges) in enumerate(self.fighter_models[model]):
                offset=-.38*u if crouch and index not in (0,1,11,12,13,14) else 0
                shift=Transform.Translation(0,0,offset)
                if attack and index in limb:
                    a=math.sin(math.pi*(now-self.last_strike)/.24)
                    kick=self.last_kick
                    pivot=Point3d(side*(.24 if kick else .44)*u,0,(.85 if kick else 1.46)*u)
                    angle=(.95, .62, 1.24)[self.attack_pose]
                    shift=shift*Transform.Rotation(-side*a*angle,Vector3d.YAxis,pivot)
                d.PushModelTransform(pose * shift)
                try:
                    d.DrawBrepShaded(body,material)
                    for edge in edges:
                        d.DrawCurve(edge,color,1)
                finally:
                    d.PopModelTransform()
        if 8 in self.keys or 9 in self.keys:
            for i in range(12):
                t=i*math.tau/12+now*4
                d.DrawLine(Line(p(self.mx+.7*math.cos(t),.7*math.sin(t),.10),
                                p(self.mx+.85*math.cos(t),.85*math.sin(t),1.4)),CAD_HUD if 8 in self.keys else TEAM[0],2)
        for start,end,cast,expires,duration,height,color in (
            (self.mx,self.ex,self.last_fire,self.beam_until,.44,self.altitude,TEAM[0]),
            (self.ex,self.mx,self.enemy_cast,self.enemy_beam,.65,self.enemy_altitude,TEAM[1])):
            if now<expires:
                progress=(now-cast)/duration
                x=start+(end-start)*progress
                beam=Line(p(x-(end-start)*.11,0,1.25+height),p(x,0,1.25+height))
                d.DrawLine(beam,color,16)
                d.DrawLine(beam,Color.White,6)
                center=p(x,0,1.25+height)
                radius=(.43+.12*math.sin(now*25))*u
                d.DrawSphere(Rhino.Geometry.Sphere(center,radius),color,2)
                d.DrawSphere(Rhino.Geometry.Sphere(center,radius*.72),Color.White,2)
        if now<self.clash_until:
            x=(self.mx+self.ex)*.5
            z=1.3+(self.altitude+self.enemy_altitude)*.5
            for i in range(12):
                a=i*math.tau/12
                d.DrawLine(Line(p(x,0,z),p(x+math.cos(a)*.9,0,z+math.sin(a)*.9)),CAD_HUD,4)

    def race_gear(self):
        self.aero=not self.aero
        self.audio.cue("gear")

    def race_view(self):
        self.overhead=not self.overhead
        self.view.Redraw()

    def step_race(self,dt,now):
        gas=bool(self.keys & {13,126})
        brake=bool(self.keys & {1,125})
        if brake:
            throttle=-20
        else:
            throttle=11 if gas else -3
        maximum=(42 if self.aero else 40) if now<self.boost_until else (30 if self.aero else 27)
        self.speed=max(0,min(maximum,self.speed+dt*(throttle+(18 if now<self.boost_until else 0))))
        steer=int(bool(self.keys & {2,124}))-int(bool(self.keys & {0,123}))
        bend=math.sin(self.distance*.012)
        self.steer_offset+=(max(-1.,min(1.,(steer-.38*bend)*self.speed/23))-self.steer_offset)*min(1.,dt*7)
        self.lateral=max(-1.4,min(1.4,self.lateral+dt*(steer*(1.18 if self.aero else 1.8)-bend*(.73 if self.aero else .5))*self.speed/27))
        if abs(self.lateral)>1:
            self.speed=max(0,self.speed-14*dt)
            if now>self.scrape_until:
                self.scrape_until=now+.46
                self.audio.cue("hit")
        previous_distance=self.distance
        self.distance+=self.speed*dt
        for rival in self.rivals:
            previous_gap=rival[0]-previous_distance
            rival[0]+=rival[2]*dt
            gap=rival[0]-self.distance
            if (now-self.race_impact>.65 and abs(rival[1]-self.lateral)<.25
                    and (abs(gap)<3.2 or previous_gap*gap<0)):
                self.race_impact=now
                self.impact_side=-1. if self.lateral<rival[1] else 1.
                self.lateral=max(-1.4,min(1.4,self.lateral+self.impact_side*.34))
                self.speed*=.70
                self.audio.cue("hit")
        self.position=1+sum(r[0]>self.distance for r in self.rivals)
        self.race_time+=dt
        for line in (900.,float(self.race_distance)):
            if previous_distance<line<=self.distance:
                crossing=self.race_time-dt*(self.distance-line)/(self.distance-previous_distance)
                self.lap_times.append(crossing-sum(self.lap_times))
        if self.distance>=self.race_distance:
            self.distance=self.race_distance
            self.result="完賽  ·  第 {} 名".format(self.position)

    def make_race_sprite(self,rival):
        from System.Drawing import Bitmap, Graphics, SolidBrush
        bitmap=Bitmap(236,200)
        graphics=Graphics.FromImage(bitmap)
        def panel(rgb,points):
            brush=SolidBrush(Color.FromArgb(*rgb))
            try:
                graphics.FillPolygon(brush,Array[Point]([Point(x,y) for x,y in points]))
            finally:
                brush.Dispose()
        navy=(24,45,86)
        trim=(223,105,59) if rival else (31,132,185)
        ivory=(236,229,207)
        for mirror in (False,True):
            def side(color,points):
                panel(color,[(236-x if mirror else x,y) for x,y in points])
            for y in (45,78,137):
                side((24,27,39),[(34,y),(52,y-3),(57,y+5),(56,y+24),(31,y+24),(29,y+7)])
            side(navy,[(15,70),(35,29),(108,45),(104,66)])
            side(ivory,[(31,57),(44,36),(103,46),(95,57)])
            side(trim,[(21,66),(35,35),(41,34),(33,60)])
            side(ivory,[(46,147),(62,93),(89,76),(100,153),(64,174)])
            side(navy,[(49,154),(64,113),(78,104),(72,149),(63,171)])
        panel(ivory,[(118,6),(135,42),(146,101),(157,160),(119,182),(82,161),(92,96),(102,42)])
        panel(trim,[(118,13),(126,41),(118,58),(111,40)])
        panel(navy,[(118,49),(132,70),(138,107),(120,129),(99,107),(104,69)])
        panel((81,181,201),[(116,55),(121,60),(111,97),(104,105),(108,72)])
        for x in (27,137):
            panel(navy,[(x,146),(x+67,155),(x+70,170),(x-10,163)])
            panel(trim,[(x,146),(x+67,155),(x+65,160),(x-4,153)])
            panel((253,107,73),[(x+12,165),(x+34,168),(x+31,173),(x+10,169)])
        graphics.Dispose()
        sprite=Rhino.Display.DisplayBitmap(bitmap)
        self.sprite_sources.append(bitmap)
        return sprite

    def draw_race(self,d,w,h):
        if self.overhead:
            self.draw_race_overhead(d,w,h)
            return
        horizon=int(h*.27)
        sky=Color.FromArgb(139,193,212)
        ground=Color.FromArgb(24,48,58)
        d.Draw2dRectangle(Rectangle(0,0,w,horizon),sky,0,sky)
        d.Draw2dRectangle(Rectangle(0,horizon,w,h-horizon),ground,0,ground)
        peak=int(w*(.58-.034*self.lateral+.04*math.sin(self.distance*.002)))
        for i in range(60):
            t=(i+1)/60
            y=int(horizon*(.15+.85*t))
            half=int(w*(.015+.32*t**1.32))
            snow=t<.24+.035*math.sin(i*.9)
            shade=Color.FromArgb(234,240,236) if snow else Color.FromArgb(105,132,153)
            d.Draw2dLine(Point(peak-half,y),Point(peak+half,y),shade,max(2,horizon//60+2))
        for i in range(30):
            x=int((i*w/30-self.distance*w*.0013-self.lateral*w*.065)%w)
            ridge=int(horizon*(.87+.035*math.sin(i*.87)))
            brush=Color.FromArgb(66,98,88)
            d.Draw2dRectangle(Rectangle(x,ridge,w//30+2,horizon-ridge),brush,0,brush)
        bend=math.sin(self.distance*.012)
        def road(depth):
            return (w*.5 + bend*(1-depth)**2*w*.24-self.lateral*depth*w*.27,
                    w*(.025+.47*depth))
        for y in range(horizon,h,3):
            depth=(y-horizon)/max(1,h-horizon)
            cx,half=road(depth)
            band=int((self.distance-24/max(.02,depth))*.38)
            shade=Color.FromArgb(47,53,70) if band%2 else Color.FromArgb(55,62,79)
            d.Draw2dLine(Point(int(cx-half),y),Point(int(cx+half),y),shade,3)
            d.Draw2dLine(Point(int(cx-half),y),Point(int(cx-half+6),y),TEAM[0] if band%2 else Color.White,3)
            d.Draw2dLine(Point(int(cx+half-6),y),Point(int(cx+half),y),TEAM[1] if band%2 else Color.White,3)
            # Diagonal hatch on the paved runoff beyond the kerbs.
            for side in (-1,1):
                edge=int(cx+side*(half+8))
                span=max(2,int(w*.035*depth))
                for stripe in range(0,span,8):
                    if (stripe+(y//3)*2)%24<8:
                        d.Draw2dLine(Point(edge+side*stripe,y),
                                     Point(edge+side*(stripe+4),y),
                                     Color.FromArgb(101,121,115) if side<0 else Color.FromArgb(64,80,74),2)
            # White shoulder lines taper toward the vanishing point.
            for side in (-1,1):
                edge=int(cx+side*half*.963)
                d.Draw2dLine(Point(edge,y),Point(edge+max(1,int(3*depth)),y),CAD_LINE,3)
            if band%2:
                for lane in (-.33,.33):
                    x=int(cx+half*lane)
                    d.Draw2dLine(Point(x,y),Point(x+max(1,int(3*depth)),y),CAD_LINE,3)
        # Repeating pit bays and tiered spectator stands share the road projection.
        for station in range(12,-1,-1):
            delta=station*16+16-self.distance%16
            depth=24/(delta+24)
            cx,half=road(depth)
            base=int(horizon+depth*(h*.90-horizon))
            height=max(3,int(h*.14*depth))
            for side in (-1,1):
                edge=int(cx+side*half*1.12)
                width=max(4,int(w*.14*depth))
                x=edge-width if side<0 else edge
                wall=Color.FromArgb(86,103,113)
                d.Draw2dRectangle(Rectangle(x,base-height,width,height),wall,0,wall)
                for row in range(1,4):
                    yy=base-height+height*row//5
                    d.Draw2dLine(Point(x,yy),Point(x+width,yy),CAD_LINE if side<0 else CAD_PANEL,max(1,height//14))
                d.Draw2dLine(Point(x,base-height),Point(x+width,base-height),Color.White,max(1,height//10))
        station_distance=self.race_distance+34-self.distance
        if 0<station_distance<245:
            perspective=24/(station_distance+24)
            base=int(horizon+perspective*(h*.9-horizon))
            cx,half=road((base-horizon)/(h-horizon))
            self.draw_finish_station(d,int(cx-half),base,max(2,int(h*.32*perspective)))
        next_line=900 if self.distance<900 else self.race_distance
        remaining=next_line-self.distance
        if 0<=remaining<140:
            projection=24/(remaining+24)
            y=int(horizon+projection*(h*.90-horizon))
            cx,half=road((y-horizon)/(h-horizon))
            width=2*half/16
            height=max(2,int(h*.019*projection))
            for row in (0,1):
                for col in range(16):
                    fill=Color.White if (row+col)%2==0 else INK
                    d.Draw2dRectangle(Rectangle(int(cx-half+col*width),y+row*height,
                                                 max(1,math.ceil(width)),height),fill,0,fill)
        def car(x,y,size,color):
            rival=color!=TEAM[0]
            sprite=self.race_sprites[int(rival)]
            d.DrawBitmap(sprite,int(x-1.18*size),int(y-1.75*size),
                         max(2,int(2.36*size)),max(2,int(2*size)))
        car_size=max(14,h*.079)
        traffic=[(dest-self.distance,lane,False) for dest,lane,_ in self.rivals]
        traffic.append((0.,self.lateral,True))
        for delta,lane,player in sorted(traffic,reverse=True):
            if delta<=-23 or delta>600: continue
            depth=24/(delta+24)
            y=horizon+depth*(h*.90-horizon)
            size=car_size*depth
            if y-1.75*size>=h: continue
            road_depth=(y-horizon)/(h-horizon)
            cx,half=road(road_depth)
            car(w*(.5+self.steer_offset*.022) if player else cx+lane*half,
                y+(math.sin(self.distance*.9)*h*.004 if player else 0),size,
                TEAM[0] if player else CAD_HUD)
        self.draw_race_impact(d,w*(.5+self.steer_offset*.022),h*.83,h)
        if time.monotonic()<self.boost_until:
            for i in range(-4,5):
                d.Draw2dLine(Point(w//2+i*11,int(h*.91)),Point(w//2+i*19,h-1),TEAM[i%2],2)

    def draw_finish_station(self,d,edge,base,size):
        # Finish control tower, glazed race-control room and garage wing.
        def face(x,y,w,h,color):
            r=Rectangle(edge+round(x*size),base+round(y*size),
                        max(1,round(w*size)),max(1,round(h*size)))
            d.Draw2dRectangle(r,color,0,color)
        concrete=Color.FromArgb(206,218,222)
        side=Color.FromArgb(94,118,135)
        glass=Color.FromArgb(44,82,106)
        face(-1.48,-.52,1.36,.52,concrete)
        face(-.46,-.52,.34,.52,side)
        face(-1.54,-.58,1.45,.08,INK)
        for bay in range(4):
            face(-1.39+bay*.23,-.33,.17,.33,glass)
        face(-.99,-.96,.47,.43,concrete)
        face(-.63,-.96,.11,.43,side)
        face(-1.09,-1.16,.65,.28,glass)
        face(-1.13,-1.20,.73,.07,CAD_LINE)
        for mullion in range(3):
            face(-1.04+mullion*.19,-1.11,.035,.18,CAD_LINE)
        face(-.85,-1.39,.025,.19,CAD_LINE)
        face(-.85,-1.39,.20,.06,CAD_HUD)
        if size>=28:
            d.Draw2dText("RACE CONTROL",INK,Point2d(edge-1.42*size,base-.49*size),
                         False,max(7,int(size*.10)))

    def draw_race_impact(self,d,x,y,h):
        age=time.monotonic()-self.race_impact
        if not 0<=age<.48: return
        for i in range(12):
            angle=i*math.tau/12
            dx=math.cos(angle)
            dy=math.sin(angle)
            radius=h*(.015+age*.19)
            tail=radius+h*.025*(1-age/.48)
            start=Point(int(x+dx*radius),int(y+dy*radius))
            end=Point(int(x+dx*tail),int(y+dy*tail))
            d.Draw2dLine(start,end,CAD_HUD if i%2 else Color.White,2)

    def draw_race_overhead(self,d,w,h):
        grass=Color.FromArgb(26,49,58)
        asphalt=Color.FromArgb(54,59,80)
        d.Draw2dRectangle(Rectangle(0,0,w,h),grass,0,grass)
        road_width=int(w*.52)
        def center(distance):
            return w*.5+(math.cos(self.distance*.012)-math.cos(distance*.012))*w*.22
        for y in range(0,h,3):
            dest=self.distance+(h*.75-y)*.44
            x=int(center(dest))
            half=road_width//2
            d.Draw2dLine(Point(x-half,y),Point(x+half,y),asphalt,3)
            edge=Color.White if int(dest/7)%2 else TEAM[1]
            d.Draw2dLine(Point(x-half,y),Point(x-half+6,y),edge,3)
            d.Draw2dLine(Point(x+half-6,y),Point(x+half,y),edge,3)
            if int(dest/9)%2:
                d.Draw2dLine(Point(x-1,y),Point(x+1,y),CAD_LINE,3)
        def car(x,y,color,scale=1.):
            x,y=int(x),int(y)
            boxes=[(-12,-14,5,9,INK),(7,-14,5,9,INK),(-13,5,6,12,INK),(7,5,6,12,INK),
                   (-10,-18,20,4,color),(-4,-22,8,18,color),(-8,-7,16,21,color),
                   (-5,-8,10,13,CAD_SKY),(-3,-7,4,3,CAD_LINE),(-2,-20,4,8,CAD_HUD),
                   (-13,10,26,5,color),(-7,14,4,4,TEAM[1]),(3,14,4,4,TEAM[1])]
            for dx,dy,a,b,fill in boxes:
                d.Draw2dRectangle(Rectangle(x+round(dx*scale),y+round(dy*scale),max(1,round(a*scale)),max(1,round(b*scale))),INK,1,fill)
        for dest,lane,_ in self.rivals:
            y=h*.75-(dest-self.distance)/.44
            if 0<y<h:
                car(center(dest)+lane*road_width*.42,y,CAD_HUD,1/(1+abs(dest-self.distance)/160))
        x=w*.5+self.lateral*road_width*.44
        y=h*.75
        car(x,y,TEAM[0])
        self.draw_race_impact(d,x,y,h)
        if time.monotonic()<self.boost_until:
            for offset in (-5,5):
                d.Draw2dLine(Point(int(x+offset),int(y+20)),Point(int(x+offset),int(y+56)),TEAM[0],4)

    def draw_fuji_map(self,d,w,h):
        # Schematic traced from the WEC circuit layout; each dot follows lap distance.
        outline=((.83,.28),(.06,.13),(.025,.17),(.064,.25),(.12,.25),(.16,.34),
                 (.235,.46),(.31,.47),(.37,.55),(.39,.66),(.48,.75),(.57,.73),
                 (.66,.61),(.71,.60),(.74,.70),(.78,.68),(.76,.56),(.79,.52),
                 (.835,.59),(.88,.56),(.86,.47),(.90,.41),(.955,.42),(.982,.35),
                 (.95,.30),(.83,.28))
        width=min(310,max(118,int(w*.24)))
        height=round(width*.61)
        left,top=w-width-13,12
        d.Draw2dRectangle(Rectangle(left,top,width,height),CAD_LINE,1,CAD_PANEL)
        d.Draw2dText("富士賽車場",CAD_LINE,Point2d(left+9,top+6),False,14)
        ax,ay=left+9,top+22
        sx,sy=width-18,height-38
        segments=[]
        total=0.
        for (x,y),(X,Y) in zip(outline,outline[1:]):
            dx,dy=(X-x)*sx,(Y-y)*sy
            length=math.hypot(dx,dy)
            segments.append((total,length,ax+x*sx,ay+y*sy,dx,dy))
            total+=length
            d.Draw2dLine(Point(round(ax+x*sx),round(ay+y*sy)),
                         Point(round(ax+X*sx),round(ay+Y*sy)),CAD_HATCH,3)
        colors=(Color.FromArgb(255,159,91),Color.FromArgb(255,112,156),CAD_HUD,TEAM[0])
        cars=[(dest,lane) for dest,lane,_ in self.rivals]+[(self.distance,self.lateral)]
        for i,((dest,lane),color) in enumerate(zip(cars,colors)):
            position=(dest%900.)/900.*total
            segment=next(seg for seg in segments if position<seg[0]+seg[1])
            start,length,x,y,dx,dy=segment
            t=(position-start)/length
            offset=lane*7
            px=round(x+dx*t-dy/length*offset)
            py=round(y+dy*t+dx/length*offset)
            d.Draw2dRectangle(Rectangle(px-4,py-4,9,9),INK,1,color)
        for i,(name,color) in enumerate(zip(("1","2","3","我方"),colors)):
            d.Draw2dText(name,color,Point2d(left+10+i*(width-20)/4,top+height-19),False,12)

    def draw_hud(self,d,w,h):
        def text(value,x,y,color,size):
            d.Draw2dText(value,color,Point2d(x,y),False,size)
        def panel(x,y,width,height,fill):
            d.Draw2dRectangle(Rectangle(x,y,width,height),CAD_LINE,1,fill)
        panel(11,11,min(w-22,325),65,CAD_PANEL)
        text(GAME_NAMES[self.mode],20,18,CAD_LINE,17)
        if self.mode==1:
            span=int(w*.39)
            height=max(17,int(h*.039))
            for x,hp,color,name in ((14,self.hp,TEAM[0],"我方"),(w-14-span,self.enemy_hp,TEAM[1],"對手")):
                panel(x,80,span,height,INK)
                if hp: panel(x,80,max(1,round(span*hp/100)),height,color)
                text("{}  {:03d}".format(name,hp),x+5,80+height+3,CAD_LINE,20)
            panel(14,h-70,span,24,INK)
            if self.charge: panel(14,h-70,max(1,round(span*self.charge/100)),24,CAD_HUD)
            text("氣力  {:02d}%".format(int(self.charge)),20,h-69,INK if self.charge>30 else Color.White,18)
            now=time.monotonic()
            if now-self.last_strike<.55:
                text(self.attack_name,int(w*.42),int(h*.25),CAD_LINE,23)
            if self.combo>1 and now-self.last_combo_hit<.7:
                banner="{} 連擊!!".format(self.combo)
                size=int(max(28,min(82,h*.10))*(1+.18*max(0,1-(now-self.last_combo_hit)*6)))
                x,y=w//2,int(h*.37)
                for dx,dy in ((-3,0),(3,0),(0,-3),(0,3),(5,6)):
                    d.Draw2dText(banner,INK,Point2d(x+dx,y+dy),True,size)
                d.Draw2dText(banner,CAD_HUD,Point2d(x,y),True,size)
        else:
            text("{:.0f} km/h   第 {} 名   BOOST {:02d}".format(self.speed*3.6,self.position,int(self.charge)),20,45,TEAM[0],15)
            text("LAP {}/2  ·  {}".format(min(2,1+int(self.distance//900)),"高速" if self.aero else "抓地"),16,83,CAD_HUD,15)
            self.draw_fuji_map(d,w,h)
            current=self.race_time-sum(self.lap_times)
            lap_status="本圈 {:.2f}s".format(current) if not self.result else "總成績 {:.2f}s".format(sum(self.lap_times))
            text(lap_status,16,104,CAD_LINE,15)
            for i,lap in enumerate(self.lap_times):
                text("第 {} 圈  {:.2f}s".format(i+1,lap),16,125+i*20,CAD_HUD,15)
            left,span=16,min(w-32,320)
            panel(left,h-19,span,8,CAD_PANEL)
            panel(left+span//2,h-20,2,10,CAD_LINE)
            fraction=min(1.,self.distance/self.race_distance)
            for dest,_,_ in self.rivals:
                panel(left+int(span*min(1.,dest/self.race_distance))-2,h-19,4,8,TEAM[1])
            panel(left+int(span*fraction)-3,h-22,6,14,TEAM[0])
            text("賽道位置  {:03.0f}%".format(fraction*100),left,h-61,CAD_LINE,13)
        if self.waiting or self.result:
            panel(w//4,h//2-28,w//2,56,CAD_PANEL)
            d.Draw2dText(self.message(),CAD_HUD,Point2d(w//2,h//2),True,25)
        elif w>420:
            text(self.message(),15,h-37,CAD_LINE,13)


def launch(doc,mode=0):
    previous=scriptcontext.sticky.get(SESSION_KEY)
    if previous:
        previous.form.Close()
    view=next((v for v in doc.Views.GetViewList(True,False)
               if v.ActiveViewport.IsPerspectiveProjection),None)
    if view is None:
        raise RuntimeError("請先打開透視視窗。")
    original_view=doc.Views.ActiveView
    if original_view is not None and original_view.ActiveViewport.IsPerspectiveProjection and not isinstance(original_view,Rhino.Display.RhinoPageView):
        view=original_view
    if mode!=3:
        doc.Views.ActiveView=view
    game=ArcadeArena(doc,view) if mode==0 else ArcadeMode(doc,view,mode)
    game.original_view=original_view
    scriptcontext.sticky[SESSION_KEY]=game
    try:
        game.start()
        game.waiting=True
        if mode==0:
            game.update()
    except Exception:
        game.form.Close()
        game.cleanup()
        raise
    if mode!=3:
        def activate_model_view():
            if scriptcontext.sticky.get(SESSION_KEY) is game and not game.closed:
                doc.Views.ActiveView=game.view
                game.view.Redraw()
        ef.Application.Instance.AsyncInvoke(Action(activate_model_view))
    return game


if __name__ == "__main__":
    Rhino.RhinoApp.InvokeOnUiThread(Action(lambda: launch(Rhino.RhinoDoc.ActiveDoc)))
