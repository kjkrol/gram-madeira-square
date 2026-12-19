package main

import (
	"github.com/kjkrol/ceremony/comp"
	"github.com/kjkrol/gram/entity/kind"
	"github.com/kjkrol/gram/plugins/board"
	"github.com/kjkrol/gram/plugins/board/cell"
	"github.com/kjkrol/gram/plugins/light"
	"github.com/kjkrol/gram/plugins/world"
)

type lanternRow struct {
	At cell.ID `yaml:"at"`
}

// lantern is a lamp standing at a bridge's head: it shines warm as far as it reaches and casts
// no shadow, its glass shining whatever the light.
type lantern struct{}

var _ board.Figure = lantern{}

func (lantern) Define(b *board.Plugin) {
	lanterns := board.NewEntities(b, board.Shape{Size: scale.Figure(1), Height: scale.Figure(4)},
		func(r lanternRow) cell.ID { return r.At })
	lanterns.Define(LanternKind,
		comp.Const(light.Source{Color: lanternColor, Strength: 1.5,
			Reach: float32(scale.Figure(10))}),
		comp.Const(light.Shadow{Cast: light.NoShadow}))
}

func (lantern) Look(a *world.Atlas, w *world.Plugin) {
	a.AddMesh(kind.Named[lanternRow](w.Kinds(), LanternKind), modelPx, mesh("lamp"))
}
