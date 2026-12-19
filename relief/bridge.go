package main

import (
	"github.com/kjkrol/gram/plugins/board/cell"
	"github.com/kjkrol/gram/plugins/bridges"
	"github.com/kjkrol/gram/plugins/minimap"
	"github.com/kjkrol/gram/plugins/world"
)

var (
	deckThickness = scale.Figure(0.2)
	// the island's road, two lanes of 15 m of the map (geography/level.yaml), and a kerb of half a
	// figure's metre either side: as wide as the deck's model (models/make.py, DECK)
	deckWidth = scale.Units(2*15) + 2*scale.Figure(0.5)
)

// bridge is a graded deck on piers, railed a metre high
type bridge struct{}

var _ bridges.Figure = bridge{}

func (bridge) Define(p *bridges.Plugin) {
	p.Types().Define(BridgeKind, bridges.Spec{
		Allows:    cell.Land,
		Width:     deckWidth,
		Thickness: deckThickness,
		Pace:      1,
		Rail:      cell.Rail{Keeps: cell.Land, Height: scale.Figure(1)},
		Pier:      scale.Figure(0.625),
	})
}

func (bridge) Look(a *world.Atlas, p *bridges.Plugin) {
	t := p.Types().Named(BridgeKind)
	// planks between railings as thick as a walker's arm, drawn out over each cell of the deck
	a.AddMesh(t.Deck(), CellSize, mesh("deck")).Lying().
		Styled(minimap.Mark{Color: deckColor, Size: 4})
	a.AddMesh(t.Pier(), CellSize, mesh("pier")).Stretched()
}
