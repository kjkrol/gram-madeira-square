package main

import (
	"embed"
	"image"
	"image/color"
	"image/jpeg"
	"log"
	"math"

	"github.com/kjkrol/gram/plugins/topography/painter"
)

// Poly Haven's, CC0, each 512 px of a 1k diffuse: the grass rocky_terrain_02, withered_grass,
// grass_ground, leafy_grass and sparse_grass; the heath aerial_rocks_01, grass_ground,
// withered_grass and brown_mud_rocks_01; the farmland brown_mud_leaves_01, grass_path_3,
// brown_mud and grass_path_2; the laurisilva's floor forest_leaves_02, forest_leaves_03 and
// mud_forest; the woodland's forest_leaves_04, leaves_forest_ground and dry_decay_leaves; the
// pinewood's forest_ground_04, forrest_ground_03 and forrest_sand_01; the rock dark_rock_02 and
// rock_3; the sand coast_sand_05 and low_tide_rocks; the road, which the lanes between houses
// take too, gravel_road and rocky_trail; the snow snow_02 and snow_01.
//
//go:embed textures/*.jpg
var textures embed.FS

// the sides of the tiles, a figure's metres: a middle tier's as wide as its photographs read from
// above, a close one's as wide as a photograph taken standing
const (
	closeSide = 2
	grassSide = 20
	heathSide = 20
	farmSide  = 20
	floorSide = 15
	rockSide  = 25
	sandSide  = 20
	roadSide  = 10
	snowSide  = 20
)

// how high the close tiles stand in relief where the ground is drawn at L0: a pixel twice as
// bright as its tile's mean so high over it, a black one as deep, in a figure's metres as the
// tiles are laid, the photographs' depths in life scaled as their widths are
const (
	grassRelief  = 0.02
	clodsRelief  = 0.03
	litterRelief = 0.02
	stoneRelief  = 0.02
	sandRelief   = 0.01
	snowRelief   = 0.01
)

// details is the texture over each kind's cells in the look named look: photographs for the
// natural look, tiles painted here for the Ghibli one.
func details(look string) map[string]painter.Detail {
	switch look {
	case NaturalLook:
		return photographed()
	case GhibliLook:
		return gouache()
	}
	log.Fatalf("no look is named %q: natural or ghibli", look)
	return nil
}

// photographed is the natural look's grounds, each in photographs of its own: a middle tier seen
// from above and a close one round a ridden unit's feet: 30 tiles of painter.MaxDetails, each
// some 2 MB of the GPU's memory.
func photographed() map[string]painter.Detail {
	road := painter.Detail{
		Middle: tier(roadSide, "road-gravel"),
		Close:  raised(stoneRelief, tier(closeSide, "road-stones")),
	}
	snow := painter.Detail{
		Middle: tier(snowSide, "snow-field"),
		Close:  raised(snowRelief, tier(closeSide, "snow-trodden")),
	}
	paint := map[string]painter.Detail{
		EarthCell: {
			Middle: mottled(groundMottle, tier(grassSide, "grass-meadow", "withered-grass")),
			Close: raised(grassRelief,
				tier(closeSide, "grass-ground", "grass-leafy", "grass-sparse")),
		},
		HeathCell: {
			Middle: mottled(groundMottle, tier(heathSide, "heath-pebbles", "grass-ground")),
			Close:  raised(grassRelief, tier(closeSide, "withered-grass", "heath-stones")),
		},
		FarmlandCell: {
			Middle: mottled(groundMottle, tier(farmSide, "farmland-clover", "farmland-path")),
			Close:  raised(clodsRelief, tier(closeSide, "farmland-earth", "farmland-tufts")),
		},
		LaurisilvaCell: {
			Middle: tier(floorSide, "laurisilva-moss"),
			Close: raised(litterRelief,
				tier(closeSide, "laurisilva-leaves", "laurisilva-soil")),
		},
		WoodlandCell: {
			Middle: tier(floorSide, "woodland-leaves"),
			Close:  raised(litterRelief, tier(closeSide, "woodland-floor", "woodland-litter")),
		},
		PinewoodCell: {
			Middle: tier(floorSide, "pinewood-ground"),
			Close:  raised(litterRelief, tier(closeSide, "pinewood-needles", "pinewood-sand")),
		},
		RockCell: {
			Middle: tier(rockSide, "rock-dark"),
			Close:  raised(stoneRelief, tier(closeSide, "rock-basalt")),
		},
		SandCell: {
			Middle: tier(sandSide, "sand-aerial"),
			Close:  raised(sandRelief, tier(closeSide, "sand-pebbles")),
		},
		RoadCell:  road,
		BuiltCell: road,
	}
	for _, name := range snowable() {
		paint[snowyCell(name)] = snow
	}
	return paint
}

// tier is the photographs named laid side of a figure's metres across
func tier(side float32, names ...string) painter.Tier {
	t := painter.Tier{Side: scale.Figure(side)}
	for _, name := range names {
		t.Tiles = append(t.Tiles, painter.Tile{Image: texture(name)})
	}
	return t
}

// how much of its middle tiles' own colours a two-tiled ground keeps from afar, where each
// tile's patches lie: the grass, the heath and the farmland a mosaic of drier and greener
const groundMottle = 0.6

// mottled is t keeping m of its tiles' own colours from afar
func mottled(m float32, t painter.Tier) painter.Tier {
	t.Mottle = m
	return t
}

// raised is t in a relief of a figure's metres
func raised(metres float32, t painter.Tier) painter.Tier {
	t.Relief = scale.Figure(metres)
	return t
}

// how much of their own colours the painted tiles keep
const paintedMuted = 0.65

// gouache is the Ghibli look's grounds, one tile painted here a ground, laid some cells across
func gouache() map[string]painter.Detail {
	detail := func(img image.Image, cells float32) painter.Detail {
		return painter.Detail{Middle: painter.Tier{
			Tiles: []painter.Tile{{Image: img, Muted: paintedMuted}},
			Side:  cells * CellSize,
		}}
	}
	earth := detail(paintedEarth(), 6)
	rock := detail(paintedRock(), 6)
	paint := map[string]painter.Detail{
		EarthCell:    earth,
		SandCell:     detail(paintedSand(), 6),
		RockCell:     rock,
		RoadCell:     detail(paintedRoad(), 3),
		BuiltCell:    rock,
		HeathCell:    earth,
		FarmlandCell: earth,
	}
	forest := detail(paintedForest(), 9)
	for _, name := range woods {
		paint[name] = forest
	}
	snow := detail(paintedSnow(), 6)
	for _, name := range snowable() {
		paint[snowyCell(name)] = snow
	}
	return paint
}

// how much of the island's photograph its land takes, the rest its kinds' colours: the grass and
// the fields less, to stay green under a rider's feet through the photograph's dry summer
const (
	photoShare = 0.9
	grassShare = 0.6
)

// photograph is the island seen from above in the look named look, nil in the Ghibli one: clear
// summer days of 2017 to 2025 put together (gramap's photo/photograph.py). Contains modified
// Copernicus Sentinel data 2017-2025.
func photograph(look string) image.Image {
	if look != NaturalLook {
		return nil
	}
	f, err := mapFile.Open("geography/photo.jpg")
	if err != nil {
		log.Fatal(err)
	}
	defer f.Close()
	img, err := jpeg.Decode(f)
	if err != nil {
		log.Fatalf("geography/photo.jpg: %v", err)
	}
	return img
}

// shading is how the sun lights the relief in the look named look.
func shading(look string) painter.Shading {
	if look == GhibliLook {
		return painter.Shading{
			Bands:      3,
			ShadowTint: color.RGBA{R: 175, G: 190, B: 235, A: 255},
			Warmth:     0.35,
		}
	}
	return painter.Shading{}
}

func texture(name string) image.Image {
	f, err := textures.Open("textures/" + name + ".jpg")
	if err != nil {
		log.Fatal(err)
	}
	defer f.Close()
	img, err := jpeg.Decode(f)
	if err != nil {
		log.Fatalf("textures/%s.jpg: %v", name, err)
	}
	return img
}

// The painted tiles are paintedPx square and seamless: their noise repeats with the tile.
const paintedPx = 256

// a tile painted by tone, a grey round a half at each point 0..1 across it, with the lights a
// little warmer and the shades a little cooler as gouache has them
func painted(tone func(x, y float64) float64) *image.RGBA {
	img := image.NewRGBA(image.Rect(0, 0, paintedPx, paintedPx))
	for y := range paintedPx {
		for x := range paintedPx {
			v := tone((float64(x)+0.5)/paintedPx, (float64(y)+0.5)/paintedPx)
			v = min(max(v, 0), 1)
			warm := (v - 0.5) * 0.12
			img.SetRGBA(x, y, color.RGBA{
				R: byteOf(v + warm),
				G: byteOf(v),
				B: byteOf(v - warm),
				A: 255,
			})
		}
	}
	return img
}

func byteOf(v float64) uint8 { return uint8(min(max(v, 0), 1)*255 + 0.5) }

func paintedEarth() *image.RGBA {
	return painted(func(x, y float64) float64 {
		return 0.5 + 0.16*(fbm(x, y, 3, 3, 1)-0.5) + 0.05*(fbm(x, y, 12, 2, 2)-0.5)
	})
}

func paintedSand() *image.RGBA {
	return painted(func(x, y float64) float64 {
		ripple := math.Sin(2 * math.Pi * (3*y + 0.4*fbm(x, y, 2, 2, 3)))
		return 0.5 + 0.05*ripple + 0.04*(fbm(x, y, 8, 2, 4)-0.5)
	})
}

// plates round seeds on a 5 by 5 lattice, each its own tone, their cracks dark
func paintedRock() *image.RGBA {
	const n = 5
	return painted(func(x, y float64) float64 {
		px, py := x*n, y*n
		ix, iy := math.Floor(px), math.Floor(py)
		near, next, tone := 9.0, 9.0, 0.5
		for dy := -1.0; dy <= 1; dy++ {
			for dx := -1.0; dx <= 1; dx++ {
				cx, cy := ix+dx, iy+dy
				sx := cx + 0.2 + 0.6*hash(wrap(cx, n), wrap(cy, n), 5)
				sy := cy + 0.2 + 0.6*hash(wrap(cx, n), wrap(cy, n), 6)
				d := math.Hypot(px-sx, py-sy)
				if d < near {
					near, next = d, near
					tone = 0.42 + 0.2*hash(wrap(cx, n), wrap(cy, n), 7)
				} else if d < next {
					next = d
				}
			}
		}
		crack := 1 - smooth(0, 0.07, next-near)
		return tone - 0.22*crack + 0.03*(fbm(x, y, 10, 2, 8)-0.5)
	})
}

// crowns on a jittered 4 by 4 lattice, each lit from the top
func paintedForest() *image.RGBA {
	const n = 4
	return painted(func(x, y float64) float64 {
		px, py := x*n, y*n
		ix, iy := math.Floor(px), math.Floor(py)
		tone := 0.36 + 0.04*(fbm(x, y, 6, 2, 9)-0.5)
		for dy := -1.0; dy <= 1; dy++ {
			for dx := -1.0; dx <= 1; dx++ {
				cx, cy := ix+dx, iy+dy
				sx := cx + 0.25 + 0.5*hash(wrap(cx, n), wrap(cy, n), 10)
				sy := cy + 0.25 + 0.5*hash(wrap(cx, n), wrap(cy, n), 11)
				r := 0.38 + 0.12*hash(wrap(cx, n), wrap(cy, n), 12)
				d := math.Hypot(px-sx, py-sy)
				if d >= r {
					continue
				}
				lit := 0.5 + 0.5*(sy-py)/r
				crown := 0.5 + 0.22*lit*(1-d/r) - 0.08*(d/r)
				tone = max(tone, crown)
			}
		}
		return tone
	})
}

func paintedSnow() *image.RGBA {
	return painted(func(x, y float64) float64 {
		return 0.5 + 0.05*(fbm(x, y, 4, 2, 13)-0.5)
	})
}

// flat, a pebble here and there
func paintedRoad() *image.RGBA {
	const n = 12
	return painted(func(x, y float64) float64 {
		tone := 0.5 + 0.03*(fbm(x, y, 16, 2, 14)-0.5)
		px, py := x*n, y*n
		ix, iy := math.Floor(px), math.Floor(py)
		if hash(wrap(ix, n), wrap(iy, n), 15) < 0.3 {
			sx := ix + 0.3 + 0.4*hash(wrap(ix, n), wrap(iy, n), 16)
			sy := iy + 0.3 + 0.4*hash(wrap(ix, n), wrap(iy, n), 17)
			if math.Hypot(px-sx, py-sy) < 0.18 {
				tone += 0.1 - 0.2*hash(wrap(ix, n), wrap(iy, n), 18)
			}
		}
		return tone
	})
}

// fbm is value noise over the tile repeating every 1/period of it, 0 to 1, octaves octaves deep,
// seeded by seed.
func fbm(x, y float64, period, octaves int, seed float64) float64 {
	sum, weight, all := 0.0, 1.0, 0.0
	for o := range octaves {
		p := period << o
		sum += weight * pnoise(x*float64(p), y*float64(p), p, seed+float64(o))
		all += weight
		weight /= 2
	}
	return sum / all
}

func pnoise(x, y float64, period int, seed float64) float64 {
	ix, iy := math.Floor(x), math.Floor(y)
	fx, fy := smooth(0, 1, x-ix), smooth(0, 1, y-iy)
	at := func(dx, dy float64) float64 {
		return hash(wrap(ix+dx, period), wrap(iy+dy, period), seed)
	}
	top := at(0, 0) + (at(1, 0)-at(0, 0))*fx
	bottom := at(0, 1) + (at(1, 1)-at(0, 1))*fx
	return top + (bottom-top)*fy
}

func wrap(v float64, period int) float64 {
	p := float64(period)
	return v - p*math.Floor(v/p)
}

func hash(x, y, seed float64) float64 {
	v := math.Sin(x*127.1+y*311.7+seed*74.7) * 43758.5453
	return v - math.Floor(v)
}

func smooth(a, b, v float64) float64 {
	t := min(max((v-a)/(b-a), 0), 1)
	return t * t * (3 - 2*t)
}
