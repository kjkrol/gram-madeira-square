package main

import (
	"fmt"
	"math/rand/v2"
	"slices"

	"github.com/kjkrol/aabbworld/geom"
	"github.com/kjkrol/aabbworld/plane"
	"github.com/kjkrol/ceremony"
	"github.com/kjkrol/ceremony/act"
	"github.com/kjkrol/ceremony/comp"
	"github.com/kjkrol/ceremony/cond"
	"github.com/kjkrol/gram/entity/kind"
	"github.com/kjkrol/gram/lod"
	"github.com/kjkrol/gram/plugins/board"
	"github.com/kjkrol/gram/plugins/board/cell"
	"github.com/kjkrol/gram/plugins/buildings"
	"github.com/kjkrol/gram/plugins/forest"
	"github.com/kjkrol/gram/plugins/light"
	"github.com/kjkrol/gram/plugins/world"
	"github.com/kjkrol/gram/plugins/world/outline"
)

// the plots a sector of a settlement may hold a lamp or a tree at: its cells' quarters
const (
	quarterColumns = 2 * sectorCells
	quarterPlots   = quarterColumns * quarterColumns
	// the built cells a settlement's sector lights a lamp among, at least
	litFrom = 16
)

// the plots off the middle of a sector's part of a settlement, each at a quarter of its cell
// whatever the part's size
var quarterLattice = func() (at [quarterPlots]geom.Vec) {
	for k := range at {
		i, j := k%quarterColumns, k/quarterColumns
		at[k] = geom.NewVec(
			float32((2*i+1)*CellSize/4-sectorCells*CellSize/2),
			float32((2*j+1)*CellSize/4-sectorCells*CellSize/2))
	}
	return at
}()

// the plots shaken a little within their quarters, so no street runs straight
var quarterShaken = func() (at [quarterPlots]geom.Vec) {
	shake := rand.New(rand.NewPCG(5, 13))
	for k := range at {
		q := float32(CellSize) / 16
		at[k] = quarterLattice[k].Add(geom.NewVec((shake.Float32()*2-1)*q, (shake.Float32()*2-1)*q))
	}
	return at
}()

// how high a settlement's palms and its dragon trees grow, metres, and of how many built
// cells one has a tree in its garden
const (
	palmsTo   = 300
	dragonsTo = 200
	gardens   = 8
)

// settlement stands over a field of the map's built cells, its buildings wherever they fit on
// them (settle): each sector of it come down to L3 raises them, one of litFrom lots or more
// lights a lamp on the lot nearest its middle, and by the sea a palm or a dragon tree, of the
// trees' kinds, grows on some lots, the buildings standing clear of them.
type settlement struct{ trees *forest.Plugin }

var (
	_ board.Figure = settlement{}
	_ board.Ruled  = settlement{}
)

func (s settlement) Rules(b *board.Plugin) {
	w := b.Read(0).World()
	lit := kind.EntryOf(LampKind, lampRow{})
	palm, dragon := s.trees.Types().Entry(PalmKind), s.trees.Types().Entry(DragonKind)
	in := yards{
		b:   b,
		lot: func(at geom.Vec) bool { return lotAt(b, at) },
		height: func(at geom.Vec) (float32, bool) {
			heights := b.Read(0).Heights()
			if heights == nil {
				return 0, false
			}
			return heights.At(at), true
		},
	}
	rules := make([]act.Rule, 0, quarterPlots+1)
	rules = append(rules, act.Branch[world.Unfold]{
		Name: "its buildings stand",
		When: cond.Self.If(cond.Always),
		Then: act.Self.Do(buildings.Raise{}),
	})
	for k := range quarterPlots {
		rules = append(rules, act.Branch[world.Unfold]{
			Name: fmt.Sprintf("plot %d", k),
			When: cond.Self.If(builtAt(b, k)),
			Then: act.OneOf(
				act.Branch[world.Unfold]{
					When: cond.Self.If(in.lampAt(k)),
					Then: act.Self.Do(world.SpawnPart{Entry: lit, At: quarterShaken[k]}),
				},
				act.Branch[world.Unfold]{
					When: cond.Self.If(in.gardenAt(k, PalmKind)),
					Then: act.Self.Do(world.SpawnPart{Entry: palm, At: quarterShaken[k]}),
				},
				act.Branch[world.Unfold]{
					When: cond.Self.If(in.gardenAt(k, DragonKind)),
					Then: act.Self.Do(world.SpawnPart{Entry: dragon, At: quarterShaken[k]}),
				}),
		})
	}
	w.Roles().Define(SettlementRole, rules...)
}

func (settlement) Define(b *board.Plugin) {
	w := b.Read(0).World()
	kind.Define[fieldRow](w.Kinds(), SettlementKind, w.Roster().Spec(world.EntityTemplate,
		append(overField(b), ceremony.Plays(w.Roles().Named(SettlementRole)))...))
}

// its lamps and its yards' trees at L2 and L3; from L4 they stand in the sheet
func (settlement) Look(a *world.Atlas, w *world.Plugin) {
	a.Add(kind.Named[fieldRow](w.Kinds(), SettlementKind), fieldPx, unseen)
}

// builtAt is the word of the k-th plot of a sector of a settlement lying on a lot of the
// settlement's part there
func builtAt(b *board.Plugin, k int) cond.Word[world.Unfold] {
	return cond.NewWord(fmt.Sprintf("built %d", k), func(u world.Unfold) bool {
		at := middle(u.Box).Add(quarterLattice[k])
		return within(u.Box, at) && lotAt(b, at)
	})
}

// lotAt reports whether at lies on a lot: a built cell no road or river runs across, water
// running by one side of it at the most
func lotAt(b *board.Plugin, at geom.Vec) bool {
	bd := b.Read(0).Board()
	c, ok := latticeAt(b, at)
	if !ok || !on(b, at, BuiltCell) || bd.Way(c).Runs() {
		return false
	}
	waters := 0
	for _, d := range sides {
		n, ok := latticeAt(b, at.Add(d))
		if !ok {
			continue
		}
		if w := bd.Way(n); w.Runs() && w.Kind.Name != cell.Named(RoadCell) {
			waters++
		}
	}
	return waters < 2
}

// yards is what the plots of a settlement hold, by its lots and its ground's heights: its
// rules are told it as a sector unfolds, and its buildings are stood clear of it.
type yards struct {
	b      *board.Plugin
	lot    func(geom.Vec) bool
	height func(geom.Vec) (float32, bool)
}

// garden is a kind of tree a settlement's yards grow: of every gardens lots the one whose seed
// draws drawn, on ground lower than below, metres.
type garden struct {
	kind  string
	drawn int
	below float32
}

var grown = []garden{
	{kind: PalmKind, drawn: 0, below: palmsTo},
	{kind: DragonKind, drawn: 1, below: dragonsTo},
}

// yard is the quarter of its lot's cell the plot at lies in, 0 and 1 the upper left and right,
// 2 and 3 the lower, and what the lot's cell draws; false off a lot
func (y yards) yard(at geom.Vec) (quarter int, seed uint64, ok bool) {
	if !y.lot(at) {
		return 0, 0, false
	}
	bd := y.b.Read(0).Board()
	c, _ := latticeAt(y.b, at)
	mid := bd.CellCenter(c)
	if at.X > mid.X {
		quarter |= 1
	}
	if at.Y > mid.Y {
		quarter |= 2
	}
	i, _ := bd.Ordinal(c)
	return quarter, lod.Seed(0, uint64(i)), true
}

// grows reports whether the k-th plot of the part box of a settlement grows g: the quarter its
// lot's seed picks, the lot one drawing it, its ground low enough
func (y yards) grows(box geom.AABB, k int, g garden) bool {
	at := middle(box).Add(quarterLattice[k])
	q, seed, ok := y.yard(at)
	if !ok || !within(box, at) || q != int(seed%4) || int(seed>>8%gardens) != g.drawn {
		return false
	}
	h, ok := y.height(at)
	return ok && h < scale.Units(g.below)
}

// lit reports whether the k-th plot of the part box of a settlement holds its lamp: the
// quarter across its cell from its garden's, of the lot heart, among lots built cells
func (y yards) lit(box geom.AABB, k int, heart cell.ID, lots int) bool {
	at := middle(box).Add(quarterLattice[k])
	q, seed, ok := y.yard(at)
	if !ok || !within(box, at) || lots < litFrom || q != 3-int(seed%4) {
		return false
	}
	c, _ := latticeAt(y.b, at)
	return c == heart
}

// kept is the ground the plots of the part box of a settlement take: a lamp's foot, a tree's
// crown
func (y yards) kept(box geom.AABB) []outline.Outline {
	heart, lots := heartOf(y.b, box, y.lot)
	var kept []outline.Outline
	keep := func(k int, side float32) {
		at := middle(box).Add(quarterShaken[k])
		kept = append(kept, outline.Outline{
			Ring: ringOf(at, geom.NewVec(side/2, side/2), geom.NewVec(1, 0), 0),
		})
	}
	for k := range quarterPlots {
		if y.lit(box, k, heart, lots) {
			keep(k, lampSide)
			continue
		}
		for _, g := range grown {
			if y.grows(box, k, g) {
				wide, _ := treeMesh(g.kind).Size()
				keep(k, wide)
			}
		}
	}
	return kept
}

// lampAt is the word of the k-th plot of a sector of a settlement holding its lamp
func (y yards) lampAt(k int) cond.Word[world.Unfold] {
	return cond.NewWord(fmt.Sprintf("lamp %d", k), func(u world.Unfold) bool {
		at := middle(u.Box).Add(quarterLattice[k])
		q, seed, ok := y.yard(at)
		if !ok || q != 3-int(seed%4) {
			return false
		}
		heart, lots := heartOf(y.b, u.Box, y.lot)
		return y.lit(u.Box, k, heart, lots)
	})
}

// gardenAt is the word of the k-th plot of a sector of a settlement growing the kind of tree
// named
func (y yards) gardenAt(k int, name string) cond.Word[world.Unfold] {
	i := slices.IndexFunc(grown, func(g garden) bool { return g.kind == name })
	return cond.NewWord(fmt.Sprintf("garden %s %d", name, k), func(u world.Unfold) bool {
		return y.grows(u.Box, k, grown[i])
	})
}

// heartOf is the built cell of box nearest its middle, the first of a tie by rows, and how
// many cells of box are built
func heartOf(b *board.Plugin, box geom.AABB, built func(geom.Vec) bool) (heart cell.ID, n int) {
	mid := middle(box)
	best := float32(-1)
	for y := box.TopLeft.Y + CellSize/2; y < box.BottomRight.Y; y += CellSize {
		for x := box.TopLeft.X + CellSize/2; x < box.BottomRight.X; x += CellSize {
			at := geom.NewVec(x, y)
			if !built(at) {
				continue
			}
			n++
			c, _ := latticeAt(b, at)
			off := at.Sub(mid)
			if d := off.X*off.X + off.Y*off.Y; best < 0 || d < best {
				heart, best = c, d
			}
		}
	}
	return heart, n
}

// on reports whether at lies on a cell of the kind named, snowed on or not
func on(b *board.Plugin, at geom.Vec, name string) bool {
	c, ok := latticeAt(b, at)
	if !ok {
		return false
	}
	n := b.Read(0).Board().Bare(c).Name
	return n == cell.Named(name) || n == cell.Named(snowyCell(name))
}

// latticeAt is the board's cell at, the lattice's under whatever room hangs over it
func latticeAt(b *board.Plugin, at geom.Vec) (cell.ID, bool) {
	l, _ := b.Read(0).Board().Lattice()
	x, y := at.X/CellSize, at.Y/CellSize
	if x < 0 || y < 0 || x >= GridWidth || y >= GridHeight {
		return 0, false
	}
	return l.At(uint32(x), uint32(y)), true
}

func middle(box geom.AABB) geom.Vec {
	return geom.NewVec((box.TopLeft.X+box.BottomRight.X)/2, (box.TopLeft.Y+box.BottomRight.Y)/2)
}

func within(box geom.AABB, at geom.Vec) bool {
	return at.X >= box.TopLeft.X && at.X < box.BottomRight.X && at.Y >= box.TopLeft.Y &&
		at.Y < box.BottomRight.Y
}

type lampRow struct{}

// the side of the ground a lamp takes
var lampSide = scale.Figure(1)

// lamp is a part of a settlement, a street lamp lit at night: it shines warm as far as it
// reaches, casts no shadow and takes none, and goes as its sector folds.
type lamp struct{}

var (
	_ board.Figure = lamp{}
	_ board.Ruled  = lamp{}
)

func (lamp) Rules(b *board.Plugin) {
	b.Read(0).World().Roles().Define(LampRole, act.Branch[world.Folding]{
		Name: "fold in",
		When: cond.Self.If(cond.Always),
		Then: act.Self.Do(world.Despawn{}),
	})
}

func (lamp) Define(b *board.Plugin) {
	w := b.Read(0).World()
	kind.Define[lampRow](w.Kinds(), LampKind, w.Roster().Spec(board.StandingTemplate,
		// a part: SpawnPart lays its box off the middle of the settlement's sector
		comp.Const(world.Position{
			AABB: plane.NewAABB(geom.NewVec(-lampSide/2, -lampSide/2), lampSide, lampSide),
		}),
		comp.Const(world.Z{Height: scale.Figure(4)}),
		comp.Const(light.Source{Color: lanternColor, Strength: 1.5, Reach: scale.Figure(10)}),
		comp.Const(light.Shadow{Cast: light.NoShadow}),
		ceremony.Plays(w.Roles().Named(LampRole))))
}

func (lamp) Look(a *world.Atlas, w *world.Plugin) {
	a.AddMesh(kind.Named[lampRow](w.Kinds(), LampKind), modelPx, mesh("lamp"))
}
