package main

import (
	"image/color"

	"github.com/kjkrol/gram/plugins/forest"
)

// foliage is what a tree is painted in far off: its crown, the lit leaves on it, its trunk, and
// what it bears, fruit or blossom, where it bears any
type foliage struct {
	crown  color.RGBA
	leaves color.RGBA
	trunk  color.RGBA
	bears  color.RGBA
}

// Madeira's trees, each a model made in Blender (models/make.py), its leaves and its bark
// pictures, sized in metres of life. No crown is wider than a cell, so each is as tall as a tree
// of its kind stands under such a crown, a young one beside a cottage of 4 m, not a veteran of
// 25. Of the laurisilva: the til, the laurel, the vinhático, the barbusano and the faia; of the
// heights: the tree heather and the Madeira cedar; brought in: the maritime pine, the
// eucalyptus, the acacia and the chestnut; of the coast and the terraces: the dragon tree, the
// palm, the banana and the vine.
func trees() map[string]forest.Spec {
	return map[string]forest.Spec{
		TilKind: tree(TilKind, 0.35, foliage{
			crown:  color.RGBA{R: 22, G: 70, B: 38, A: 255},
			leaves: color.RGBA{R: 50, G: 104, B: 52, A: 255},
			trunk:  color.RGBA{R: 62, G: 48, B: 36, A: 255},
		}),
		LaurelKind: tree(LaurelKind, 0.35, foliage{
			crown:  color.RGBA{R: 30, G: 84, B: 42, A: 255},
			leaves: color.RGBA{R: 64, G: 122, B: 58, A: 255},
			trunk:  color.RGBA{R: 72, G: 54, B: 38, A: 255},
			bears:  color.RGBA{R: 226, G: 218, B: 150, A: 255},
		}),
		VinhaticoKind: tree(VinhaticoKind, 0.35, foliage{
			crown:  color.RGBA{R: 44, G: 96, B: 48, A: 255},
			leaves: color.RGBA{R: 150, G: 96, B: 60, A: 255},
			trunk:  color.RGBA{R: 96, G: 64, B: 44, A: 255},
		}),
		BarbusanoKind: tree(BarbusanoKind, 0.35, foliage{
			crown:  color.RGBA{R: 40, G: 76, B: 36, A: 255},
			leaves: color.RGBA{R: 86, G: 112, B: 48, A: 255},
			trunk:  color.RGBA{R: 58, G: 46, B: 38, A: 255},
		}),
		FaiaKind: tree(FaiaKind, 0.35, foliage{
			crown:  color.RGBA{R: 66, G: 110, B: 46, A: 255},
			leaves: color.RGBA{R: 112, G: 150, B: 64, A: 255},
			trunk:  color.RGBA{R: 90, G: 74, B: 56, A: 255},
			bears:  color.RGBA{R: 128, G: 44, B: 62, A: 255},
		}),
		ChestnutKind: tree(ChestnutKind, 0.35, foliage{
			crown:  color.RGBA{R: 58, G: 112, B: 44, A: 255},
			leaves: color.RGBA{R: 132, G: 160, B: 62, A: 255},
			trunk:  color.RGBA{R: 84, G: 62, B: 44, A: 255},
			bears:  color.RGBA{R: 198, G: 206, B: 104, A: 255},
		}),
		AcaciaKind: tree(AcaciaKind, 0.35, foliage{
			crown:  color.RGBA{R: 70, G: 104, B: 62, A: 255},
			leaves: color.RGBA{R: 214, G: 190, B: 70, A: 255},
			trunk:  color.RGBA{R: 70, G: 58, B: 48, A: 255},
		}),
		HeatherKind: tree(HeatherKind, 0.5, foliage{
			crown:  color.RGBA{R: 98, G: 112, B: 62, A: 255},
			leaves: color.RGBA{R: 156, G: 160, B: 100, A: 255},
			trunk:  color.RGBA{R: 92, G: 72, B: 52, A: 255},
			bears:  color.RGBA{R: 232, G: 220, B: 226, A: 255},
		}),
		VineKind: tree(VineKind, 0.5, foliage{
			crown:  color.RGBA{R: 96, G: 132, B: 52, A: 255},
			leaves: color.RGBA{R: 148, G: 172, B: 70, A: 255},
			trunk:  color.RGBA{R: 86, G: 66, B: 48, A: 255},
			bears:  color.RGBA{R: 96, G: 62, B: 124, A: 255},
		}),
		PineKind: tree(PineKind, 0.3, foliage{
			crown:  color.RGBA{R: 38, G: 90, B: 70, A: 255},
			leaves: color.RGBA{R: 54, G: 108, B: 82, A: 255},
			trunk:  color.RGBA{R: 84, G: 58, B: 40, A: 255},
			bears:  color.RGBA{R: 124, G: 88, B: 56, A: 255},
		}),
		CedarKind: tree(CedarKind, 0.3, foliage{
			crown:  color.RGBA{R: 44, G: 82, B: 84, A: 255},
			leaves: color.RGBA{R: 86, G: 124, B: 122, A: 255},
			trunk:  color.RGBA{R: 104, G: 72, B: 56, A: 255},
		}),
		EucalyptusKind: tree(EucalyptusKind, 0.6, foliage{
			crown:  color.RGBA{R: 84, G: 116, B: 96, A: 255},
			leaves: color.RGBA{R: 134, G: 158, B: 136, A: 255},
			trunk:  color.RGBA{R: 196, G: 184, B: 164, A: 255},
		}),
		DragonKind: tree(DragonKind, 0.15, foliage{
			crown:  color.RGBA{R: 62, G: 98, B: 66, A: 255},
			leaves: color.RGBA{R: 110, G: 140, B: 92, A: 255},
			trunk:  color.RGBA{R: 150, G: 132, B: 112, A: 255},
			bears:  color.RGBA{R: 222, G: 132, B: 52, A: 255},
		}),
		PalmKind: tree(PalmKind, 0.65, foliage{
			crown:  color.RGBA{R: 52, G: 110, B: 48, A: 255},
			leaves: color.RGBA{R: 98, G: 150, B: 60, A: 255},
			trunk:  color.RGBA{R: 120, G: 92, B: 64, A: 255},
			bears:  color.RGBA{R: 224, G: 150, B: 52, A: 255},
		}),
		BananaKind: tree(BananaKind, 0.65, foliage{
			crown:  color.RGBA{R: 72, G: 136, B: 50, A: 255},
			leaves: color.RGBA{R: 136, G: 180, B: 66, A: 255},
			trunk:  color.RGBA{R: 112, G: 124, B: 62, A: 255},
			bears:  color.RGBA{R: 226, G: 208, B: 84, A: 255},
		}),
	}
}

// colours are f as a tree is painted in it far off
func (f foliage) colours() forest.Colours {
	return forest.Colours{Crown: f.crown, Leaves: f.leaves, Trunk: f.trunk, Bears: f.bears}
}

// tree is the kind of tree standing as the model of its name, swaying as far as sway says
func tree(name string, sway float32, f foliage) forest.Spec {
	return forest.Spec{
		Mesh:    treeMesh(name),
		Sway:    sway,
		Colours: f.colours(),
	}
}
