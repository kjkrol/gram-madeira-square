package main

import (
	"cmp"
	"math"
	"slices"

	"github.com/kjkrol/aabbworld/geom"
	"github.com/kjkrol/gram/lod"
	"github.com/kjkrol/gram/plugins/board"
	"github.com/kjkrol/gram/plugins/board/cell"
	"github.com/kjkrol/gram/plugins/buildings"
	"github.com/kjkrol/gram/plugins/world/outline"
)

// how a settlement's buildings keep off each other and off its streets, and how they are tried
var (
	// the path left between two buildings, a walker passing another on it
	alley = scale.Figure(1.2)
	// the pavement between a street's edge and the fronts along it
	pavement = scale.Figure(0.5)
	// how far apart the places along a street a front is tried at lie
	lotStep = scale.Figure(1)
)

const (
	// the buildings tried on a cell, each of the kind its own seed draws
	tried = 8
	// the degrees a front strays off its street, and a building off its settlement's way
	frontStray = 3
	wayStray   = 6
)

// street is a stretch of a road's middle line and half the road's width.
type street struct {
	from geom.Vec
	to   geom.Vec
	half float32
}

// nearest is the point of the stretch nearest at
func (s street) nearest(at geom.Vec) geom.Vec {
	along := s.to.Sub(s.from)
	l := along.X*along.X + along.Y*along.Y
	if l == 0 {
		return s.from
	}
	off := at.Sub(s.from)
	t := min(max((off.X*along.X+off.Y*along.Y)/l, 0), 1)
	return geom.NewVec(s.from.X+along.X*t, s.from.Y+along.Y*t)
}

// layout is a settlement being stood: the ground its buildings stand on and the dry ground
// their corners may reach over, its streets and the ground its yards keep free for their trees
// and its lamp.
type layout struct {
	b       *board.Plugin
	w       *buildings.Write
	ground  func(geom.Vec) bool
	dry     func(geom.Vec) bool
	streets []street
	kept    []outline.Outline
	way     float32
}

// place is where a building may stand: by a street, at its middle line, its front a pavement
// off the street's edge the way out; or off the streets, its middle at at.
type place struct {
	at   geom.Vec
	out  geom.Vec
	half float32
}

// settle stands the buildings of the settlement over the field r: as many on each cell to build
// on as fit there, the cells by a street first, each fronting a street it lies by or lying the
// settlement's way; a church or a chapel by its heart, a fort on a parish's shore
func settle(b *board.Plugin, w *buildings.Write, level *board.Level, r fieldRow,
	lot, shore func(geom.Vec) bool) {
	bd := b.Read(0).Board()
	from, to := bd.CellCenter(r.From), bd.CellCenter(r.To)
	half := geom.NewVec(CellSize/2, CellSize/2)
	box := geom.AABB{TopLeft: from.Sub(half), BottomRight: to.Add(half)}
	first, _ := bd.Ordinal(r.From)
	t := layout{
		b:       b,
		w:       w,
		ground:  groundOf(b, level),
		dry:     dryOf(b, level),
		streets: streetsBy(b, level, box),
		kept:    yards{b: b, lot: lot, height: heightsOf(level)}.kept(box),
		way:     float32(lod.Seed(1, uint64(first)) % 90),
	}
	heart, n := heartOf(b, box, lot)
	fort, near := cell.ID(0), float32(-1)
	var mids []geom.Vec
	for y := from.Y; y <= to.Y; y += CellSize {
		for x := from.X; x <= to.X; x += CellSize {
			mid := geom.NewVec(x, y)
			if !t.ground(mid) {
				continue
			}
			mids = append(mids, mid)
			c, _ := bd.Grid.CellAt(mid)
			if n < parish || !lot(mid) || !shore(mid) || c == heart {
				continue
			}
			off := mid.Sub(bd.CellCenter(heart))
			if d := off.X*off.X + off.Y*off.Y; near < 0 || d < near {
				fort, near = c, d
			}
		}
	}
	switch {
	case n >= parish:
		t.one(IgrejaKind, bd.CellCenter(heart))
	case n >= litFrom:
		t.one(ChapelKind, bd.CellCenter(heart))
	}
	if near >= 0 {
		t.one(ForteKind, bd.CellCenter(fort))
	}
	slices.SortStableFunc(mids, func(a, b geom.Vec) int {
		return cmp.Compare(t.toStreet(a), t.toStreet(b))
	})
	for _, mid := range mids {
		places := t.places(mid)
		for k := range tried {
			t.stand(buildingOn(b, mid, k, lot, shore), mid, places, uint64(k))
		}
	}
}

// one stands a building of the kind name on the cell round mid, the first place it fits at
func (t *layout) one(name string, mid geom.Vec) {
	t.stand(name, mid, t.places(mid), 0)
}

// heightsOf is level's heights, none where it has none
func heightsOf(level *board.Level) func(geom.Vec) (float32, bool) {
	heights := level.Heights()
	return func(at geom.Vec) (float32, bool) {
		if heights == nil {
			return 0, false
		}
		return heights(at), true
	}
}

// streetsBy is the stretches of the roads level lays across box and a cell round it, each from
// a cell's middle halfway towards the cell it runs on to
func streetsBy(b *board.Plugin, level *board.Level, box geom.AABB) []street {
	bd := b.Read(0).Board()
	var streets []street
	for y := box.TopLeft.Y - CellSize/2; y < box.BottomRight.Y+CellSize; y += CellSize {
		for x := box.TopLeft.X - CellSize/2; x < box.BottomRight.X+CellSize; x += CellSize {
			c, ok := bd.Grid.CellAt(geom.NewVec(x, y))
			if !ok {
				continue
			}
			w, crossed := level.Way(c)
			if !crossed || w.Kind != RoadCell {
				continue
			}
			mid := bd.CellCenter(c)
			runs := false
			for i := range 8 {
				n, ok := bd.Grid.Toward(c, i)
				if !ok || !w.Links.Has(i) {
					continue
				}
				on := bd.CellCenter(n)
				streets = append(streets, street{
					from: mid,
					to:   geom.NewVec((mid.X+on.X)/2, (mid.Y+on.Y)/2),
					half: w.Width / 2,
				})
				runs = true
			}
			if !runs {
				streets = append(streets, street{from: mid, to: mid, half: w.Width / 2})
			}
		}
	}
	return streets
}

// toStreet is how far at lies from the nearest of the town's streets, past every cell round it
// where none runs within a cell
func (t *layout) toStreet(at geom.Vec) float32 {
	far := float32(2 * CellSize)
	for _, s := range t.streets {
		off := s.nearest(at).Sub(at)
		far = min(far, float32(math.Hypot(float64(off.X), float64(off.Y))))
	}
	return far
}

// places are where the buildings of the cell round mid are tried, in turn: along each street
// running by the cell, a step apart and either side of it, from the street's start; then over
// the cell, its corners, the middles of its sides and its middle
func (t *layout) places(mid geom.Vec) []place {
	var by []place
	reach := float32(CellSize)/2 + widest()
	for _, s := range t.streets {
		d := s.to.Sub(s.from)
		l := float32(math.Hypot(float64(d.X), float64(d.Y)))
		near := s.nearest(mid).Sub(mid)
		if l == 0 || max(f32Abs(near.X), f32Abs(near.Y)) > reach {
			continue
		}
		dir := geom.NewVec(d.X/l, d.Y/l)
		for u := float32(0); u <= l; u += lotStep {
			at := geom.NewVec(s.from.X+dir.X*u, s.from.Y+dir.Y*u)
			for _, side := range [2]float32{1, -1} {
				by = append(by, place{at: at, out: geom.NewVec(-dir.Y*side, dir.X*side),
					half: s.half})
			}
		}
	}
	for _, k := range [9][2]float32{
		{-1, -1}, {1, -1}, {1, 1}, {-1, 1}, {0, -1}, {1, 0}, {0, 1}, {-1, 0}, {0, 0},
	} {
		by = append(by, place{at: geom.NewVec(mid.X+k[0]*CellSize/3, mid.Y+k[1]*CellSize/3)})
	}
	return by
}

// stand stands a building of the kind name on the cell round mid at the first of places it fits
// at, its middle on that cell, and reports whether it has: by a street fronting it, a yard before
// it where the street runs by on the next cell, off the streets lying the settlement's way one
// of four times round, strayed by seed
func (t *layout) stand(name string, mid geom.Vec, places []place, seed uint64) bool {
	half := halves()[name]
	bd := t.b.Read(0).Board()
	c, _ := bd.Grid.CellAt(mid)
	i, _ := bd.Ordinal(c)
	box := geom.NewAABB(mid.Sub(geom.NewVec(CellSize/2, CellSize/2)),
		mid.Add(geom.NewVec(CellSize/2, CellSize/2)))
	drawn := lod.Seed(3, uint64(i*tried)+seed)
	for _, p := range places {
		at, turn := p.at, t.way+float32(drawn>>8%4)*90
		turn += float32(drawn%(2*wayStray+1)) - wayStray
		if p.out != (geom.Vec{}) {
			off := p.half + pavement + half.X
			yard, ok := into(p.at, p.out, off, box)
			if !ok || yard > CellSize/2 {
				continue
			}
			off += yard
			at = geom.NewVec(p.at.X+p.out.X*off, p.at.Y+p.out.Y*off)
			turn = float32(math.Atan2(float64(-p.out.Y), float64(-p.out.X))*180/math.Pi) +
				float32(drawn%(2*frontStray+1)) - frontStray
		}
		if on, ok := bd.Grid.CellAt(at); !ok || on != c || !t.fits(at, half, turn) {
			continue
		}
		t.w.Stand(name, buildings.Row{
			Mid:    [2]float32{at.X, at.Y},
			Turn:   turn,
			Floors: 1,
		})
		return true
	}
	return false
}

// into is how much farther than off along out from at its middle comes into box, a hair past
// its edge; false where it never does
func into(at, out geom.Vec, off float32, box geom.AABB) (float32, bool) {
	lo, hi := off, float32(math.MaxFloat32)
	for k, d := range [2]float32{out.X, out.Y} {
		p := [2]float32{at.X, at.Y}[k]
		a := [2]float32{box.TopLeft.X, box.TopLeft.Y}[k]
		b := [2]float32{box.BottomRight.X, box.BottomRight.Y}[k]
		switch {
		case f32Abs(d) < 1e-6:
			if p < a || p >= b {
				return 0, false
			}
		default:
			s, e := (a-p)/d, (b-p)/d
			lo, hi = max(lo, min(s, e)+lotStep/8), min(hi, max(s, e))
		}
	}
	if lo >= hi {
		return 0, false
	}
	return lo - off, true
}

// fits reports whether a building half deep and wide may stand at, turned so many degrees: its
// middle on the ground to build on and no corner over water, off every street, an alley off
// whatever stands and clear of the yards' ground
func (t *layout) fits(at, half geom.Vec, turn float32) bool {
	sin, cos := math.Sincos(float64(turn) * math.Pi / 180)
	dir := geom.NewVec(float32(cos), float32(sin))
	if !t.ground(at) {
		return false
	}
	foot := ringOf(at, half, dir, 0)
	for i, p := range foot {
		q := foot[(i+1)%len(foot)]
		if !t.dry(p) || !t.dry(geom.NewVec((p.X+q.X)/2, (p.Y+q.Y)/2)) {
			return false
		}
	}
	reach := max(half.X, half.Y) * math.Sqrt2
	for _, s := range t.streets {
		near := s.nearest(at).Sub(at)
		if max(f32Abs(near.X), f32Abs(near.Y)) > reach+s.half+pavement {
			continue
		}
		if s.off(at, half, dir) < s.half+pavement/2 {
			return false
		}
	}
	room := outline.Outline{Ring: ringOf(at, half, dir, alley)}
	for _, k := range t.kept {
		if room.Meets(k) {
			return false
		}
	}
	free := true
	t.b.Read(0).World().Read(0).Outlines().Meeting(room, func(outline.Laid) bool {
		free = false
		return false
	})
	return free
}

// ringOf is the corners of a box half deep and wide round at, its depth along dir, grown by
// grow every way
func ringOf(at, half, dir geom.Vec, grow float32) []geom.Vec {
	x, y := half.X+grow, half.Y+grow
	ring := make([]geom.Vec, 0, 4)
	for _, c := range [4][2]float32{{-x, -y}, {x, -y}, {x, y}, {-x, y}} {
		ring = append(ring, geom.NewVec(at.X+c[0]*dir.X-c[1]*dir.Y, at.Y+c[0]*dir.Y+c[1]*dir.X))
	}
	return ring
}

// off is how far the stretch's middle line runs from a box half deep and wide round at, its
// depth along dir: zero where it runs through it
func (s street) off(at, half, dir geom.Vec) float32 {
	const steps = 8
	least := float32(math.MaxFloat32)
	for i := range steps + 1 {
		k := float32(i) / steps
		p := geom.NewVec(s.from.X+(s.to.X-s.from.X)*k-at.X, s.from.Y+(s.to.Y-s.from.Y)*k-at.Y)
		dx := max(f32Abs(p.X*dir.X+p.Y*dir.Y)-half.X, 0)
		dy := max(f32Abs(p.Y*dir.X-p.X*dir.Y)-half.Y, 0)
		least = min(least, float32(math.Hypot(float64(dx), float64(dy))))
	}
	return least
}

func f32Abs(v float32) float32 {
	if v < 0 {
		return -v
	}
	return v
}
