package main

import (
	"image/color"
	"math"
	"slices"
	"sync"

	"github.com/kjkrol/aabbworld/geom"
	"github.com/kjkrol/gram/lod"
	"github.com/kjkrol/gram/plugins/board"
	"github.com/kjkrol/gram/plugins/buildings"
)

// modelled is the kinds of buildings the island stands, each a model made in Blender, its file
// named as its kind
var modelled = []string{
	ElementarKind, PescadorKind, AlpendreKind, SobradoKind, VendaKind, QuintaKind, MoradiaKind,
	PredioKind, ModernaKind, BlocoKind, AdegaKind, EngenhoKind, SantanaKind, PalheiroKind,
	IgrejaKind, ChapelKind, ForteKind, FarolKind,
}

// madeiran is how the island's houses are washed: the colours of the 2054 buildings OpenStreetMap
// tags on Madeira (building:colour, 2026-11-20), the bright ones softened to pastels, white and
// cream nearly two in three
var madeiran = []buildings.Wash{
	{Colour: color.RGBA{R: 247, G: 246, B: 240, A: 255}, Share: 30},
	{Colour: color.RGBA{R: 246, G: 240, B: 212, A: 255}, Share: 34},
	{Colour: color.RGBA{R: 239, G: 210, B: 164, A: 255}, Share: 9},
	{Colour: color.RGBA{R: 239, G: 192, B: 180, A: 255}, Share: 8},
	{Colour: color.RGBA{R: 242, G: 228, B: 162, A: 255}, Share: 7},
	{Colour: color.RGBA{R: 216, G: 215, B: 210, A: 255}, Share: 7},
	{Colour: color.RGBA{R: 183, G: 207, B: 224, A: 255}, Share: 3},
	{Colour: color.RGBA{R: 198, G: 220, B: 188, A: 255}, Share: 2},
}

// limed is the kinds of houses washed, each a colour of its own, and beside its walls what else
// of its model takes the wash
var limed = map[string][]string{
	ElementarKind: {"chimney"},
	PescadorKind:  nil,
	AlpendreKind:  {"chimney"},
	SobradoKind:   {"chimney"},
	VendaKind:     nil,
	QuintaKind:    {"tower"},
	MoradiaKind:   nil,
	PredioKind:    nil,
	ModernaKind:   nil,
	BlocoKind:     nil,
}

// share is a kind of building and how many of a hundred houses of its neighbourhood are of it
type share struct {
	kind string
	of   uint64
}

// what stands in a town's streets, in a village and out among the fields
var (
	town = []share{
		{MoradiaKind, 32},
		{PredioKind, 28},
		{BlocoKind, 14},
		{SobradoKind, 14},
		{ModernaKind, 12},
	}
	village = []share{
		{SobradoKind, 28},
		{ElementarKind, 22},
		{AlpendreKind, 14},
		{VendaKind, 12},
		{ModernaKind, 10},
		{QuintaKind, 6},
		{AdegaKind, 5},
		{EngenhoKind, 3},
	}
	hamlet = []share{
		{ElementarKind, 38},
		{AlpendreKind, 26},
		{PalheiroKind, 20},
		{SobradoKind, 10},
		{AdegaKind, 6},
	}
)

// a settlement of so many built cells has a church at its heart, a chapel under them, and a
// fort on its shore
const parish = 40

// thatch stands so many cells round Santana, a house in three of its hamlets and villages
const (
	santanaX   = 390
	santanaY   = 90
	santanaFar = 45
)

func pick(of []share, seed uint64) string {
	at := seed % 100
	for _, s := range of {
		if at < s.of {
			return s.kind
		}
		at -= s.of
	}
	return of[0].kind
}

// homes is the kinds of buildings a settlement stands, their sizes in metres as in life.
type homes struct{}

var _ buildings.Figure = homes{}

func (homes) Define(p *buildings.Plugin) {
	for _, name := range modelled {
		// in the way as high as a walker is tall
		spec := buildings.Spec{Mesh: mesh(name), Clear: scale.Figure(2), Stone: basalt}
		if more, washed := limed[name]; washed {
			spec.Mesh = spec.Mesh.Marked(append([]string{"front", "back", "side"}, more...)...)
			spec.Washes = madeiran
		}
		if slices.Contains(entered, name) {
			// seen into by its panes, its door open into its room for whoever is sent in, steps of
			// basalt before it on a slope
			spec.Mesh = spec.Mesh.Glazed("glass")
			spec.Inward = true
			spec.Stairs = scale.Figure(doorsteps)
		}
		p.Types().Define(name, spec)
	}
}

// entered is the kinds whose models are houses with rooms: walls open at their windows and
// their door, a floor and a lamp a storey within, a leaf hung in the door
var entered = []string{
	ElementarKind, PescadorKind, AlpendreKind, SobradoKind, VendaKind, QuintaKind, MoradiaKind,
	PredioKind, ModernaKind, BlocoKind, AdegaKind, EngenhoKind, FarolKind,
}

// the steps before a house's door climb so many metres at the most
const doorsteps = 2.5

// the island's dark stone, a building's footing where the ground falls away under it
var basalt = color.RGBA{R: 78, G: 76, B: 80, A: 255}

// halves is half the length and half the width each kind's model takes of the ground
var halves = sync.OnceValue(func() map[string]geom.Vec {
	of := make(map[string]geom.Vec, len(modelled))
	for _, name := range modelled {
		var h geom.Vec
		for _, c := range mesh(name).Footprint() {
			h.X, h.Y = max(h.X, max(c[0], -c[0])), max(h.Y, max(c[1], -c[1]))
		}
		of[name] = h
	}
	return of
})

// widest is the side of the box round the largest building at its worst turn
func widest() float32 {
	var w float32
	for _, h := range halves() {
		w = max(w, 2*float32(math.Hypot(float64(h.X), float64(h.Y))))
	}
	return w
}

// laid says whether a point lies on a cell level lays built with no way across it and water
// running by one side of it at the most, while the board has no cells yet: between two
// waters their beds leave no ground to build on
func laid(b *board.Plugin, level *board.Level) func(geom.Vec) bool {
	grid := b.Read(0).Board().Grid
	runs := func(at geom.Vec) bool {
		c, ok := grid.CellAt(at)
		if !ok {
			return false
		}
		w, crossed := level.Way(c)
		return crossed && w.Kind != RoadCell
	}
	return func(at geom.Vec) bool {
		c, ok := grid.CellAt(at)
		if !ok {
			return false
		}
		if name, crossed := level.Kind(c); name != BuiltCell || crossed {
			return false
		}
		waters := 0
		for _, d := range sides {
			if runs(at.Add(d)) {
				waters++
			}
		}
		return waters < 2
	}
}

// groundOf says whether a point lies on ground a building may stand on, while the board has no
// cells yet: a cell level lays built, a road across it or nothing
func groundOf(b *board.Plugin, level *board.Level) func(geom.Vec) bool {
	grid := b.Read(0).Board().Grid
	return func(at geom.Vec) bool {
		c, ok := grid.CellAt(at)
		if !ok {
			return false
		}
		name, crossed := level.Kind(c)
		if name != BuiltCell {
			return false
		}
		w, _ := level.Way(c)
		return !crossed || w.Kind == RoadCell
	}
}

// dryOf says whether a point lies on dry ground no water runs across, while the board has no
// cells yet: what a building's corner may reach over
func dryOf(b *board.Plugin, level *board.Level) func(geom.Vec) bool {
	grid := b.Read(0).Board().Grid
	return func(at geom.Vec) bool {
		c, ok := grid.CellAt(at)
		if !ok {
			return false
		}
		name, crossed := level.Kind(c)
		if name == WaterCell || name == "" {
			return false
		}
		w, _ := level.Way(c)
		return !crossed || w.Kind == RoadCell
	}
}

// shoreOf says whether a point lies beside the sea, while the board has no cells yet
func shoreOf(b *board.Plugin, level *board.Level) func(geom.Vec) bool {
	grid := b.Read(0).Board().Grid
	return func(at geom.Vec) bool {
		for _, d := range round {
			c, ok := grid.CellAt(geom.NewVec(at.X+d[0]*CellSize, at.Y+d[1]*CellSize))
			if !ok {
				continue
			}
			if name, _ := level.Kind(c); name == WaterCell {
				return true
			}
		}
		return false
	}
}

// the ways to the cells sharing a side with one
var sides = [4]geom.Vec{
	{X: CellSize},
	{X: -CellSize},
	{Y: CellSize},
	{Y: -CellSize},
}

var round = [8][2]float32{
	{-1, -1},
	{0, -1},
	{1, -1},
	{-1, 0},
	{1, 0},
	{-1, 1},
	{0, 1},
	{1, 1},
}

// buildingOn is the kind of the k-th building tried on the built cell round mid: a town's where
// all the cells round it are built but one at most, a village's among four or more, a hamlet's
// else; out of a town a fisherman's by the sea and Santana's thatch round Santana, one in three
// each
func buildingOn(b *board.Plugin, mid geom.Vec, k int, built, shore func(geom.Vec) bool) string {
	c, _ := b.Read(0).Board().Grid.CellAt(mid)
	i, _ := b.Read(0).Board().Ordinal(c)
	seed := lod.Seed(2, uint64(i*tried+k))
	beside := 0
	for _, d := range round {
		if built(geom.NewVec(mid.X+d[0]*CellSize, mid.Y+d[1]*CellSize)) {
			beside++
		}
	}
	if beside >= 7 {
		return pick(town, seed)
	}
	santana := geom.NewVec((santanaX+0.5)*CellSize, (santanaY+0.5)*CellSize)
	switch off := mid.Sub(santana); {
	case seed>>8%3 == 0 && shore(mid):
		return PescadorKind
	case seed>>8%3 == 1 && off.X*off.X+off.Y*off.Y < santanaFar*santanaFar*CellSize*CellSize:
		return SantanaKind
	case beside >= 4:
		return pick(village, seed)
	}
	return pick(hamlet, seed)
}

// lighthouses stands a lighthouse on the island's western end and on its eastern one
func lighthouses(b *board.Plugin, w *buildings.Write, level *board.Level) {
	grid := b.Read(0).Board().Grid
	stand := func(x int) bool {
		for y := 0; y < GridHeight; y++ {
			mid := geom.NewVec((float32(x)+0.5)*CellSize, (float32(y)+0.5)*CellSize)
			c, ok := grid.CellAt(mid)
			if !ok {
				continue
			}
			name, crossed := level.Kind(c)
			if name == WaterCell || name == BuiltCell || name == "" || crossed {
				continue
			}
			w.Stand(FarolKind, buildings.Row{Mid: [2]float32{mid.X, mid.Y}, Floors: 1})
			return true
		}
		return false
	}
	for x := 0; x < GridWidth && !stand(x); x++ {
	}
	for x := GridWidth - 1; x >= 0 && !stand(x); x-- {
	}
}
