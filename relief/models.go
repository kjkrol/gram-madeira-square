package main

import (
	"embed"
	"strings"

	"github.com/kjkrol/gram/model"
)

// how many pixels a side a model's photograph is taken at
const modelPx = 64

//go:embed models/*.glb
var modelFiles embed.FS

// mesh is the model of that name made in Blender (models/make.py), a metre of life there as
// tall as a figure's metre stands on the island
func mesh(name string) model.Mesh {
	return model.MustFS(modelFiles, "models/"+name+".glb").Scaled(scale.Figure(1))
}

// treeMesh is the model of the tree named name, its file's name hyphened
func treeMesh(name string) model.Mesh { return mesh(strings.ReplaceAll(name, " ", "-")) }
