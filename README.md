# Tata Altroz 3D model

A free 3D model of the 2020–2022 Tata Altroz, real size, built from scratch in Blender.

![Front view](images/front.png)

| Back | Side |
|---|---|
| ![Back view](images/back.png) | ![Side view](images/side.png) |

## Download

| File | Best for | Detail |
|---|---|---|
| [altroz.glb](models/altroz.glb) | Renders, 3D viewers, most 3D programs | 1.6 million triangles, 44 MB |
| [altroz-light.glb](models/altroz-light.glb) | Games and web pages | 308,000 triangles, 8.7 MB |
| [altroz.blend](models/altroz.blend) | Editing in Blender (made with 5.3) | 1.1 million faces, 48 MB |

- **Size:** metres, 3.99 m long, standing on the ground and centred between the axles.
- **Recolour it:** change the material called `Paint`. Every surface has a plainly named material, such as `Glass`, `Chrome` or `Seats`.
- **Wheels** are four separate objects with their centre at the axle, so they can turn.
- **Inside** is a simple cabin that looks right through the windows, not a detailed dashboard.

## Worth knowing

- It's modelled on one real car, with 16-hole steel wheels, aftermarket fog lamps and guards on the rear bumper corners. Other versions differ.
- The shape is measured from photos, not from factory drawings. It looks right, but don't use it to make parts that must fit.
- The doors, bonnet and tailgate don't open.
- Tata's badge is left out because it's a trademark.

## Licence

The model and pictures are [CC BY 4.0](LICENSE): use them for anything, including paid work, as long as you give credit. For example:

> Tata Altroz 3D model by anjalafghan, CC BY 4.0, https://github.com/anjalafghan/tata-altroz-3d

The scripts in `source/` are under the [MIT licence](source/LICENSE).

This is a fan project. It isn't made, approved or supported by Tata Motors. "Tata" and "Altroz" are their trademarks, and the car's design belongs to them. This licence covers only the work in this repository.

## Credits

- **[SQUIR](https://www.renderhub.com/squir/tata-altroz-2020)** made a very detailed Altroz model in 2019. Seeing it is part of why this one exists. **None of their files, shapes or textures are used here.** If you need more detail, buy theirs.
- Owners' and dealers' photos of the car helped check its proportions and the outlines of the lights and trim. No photo is included here.
- Built with [Blender](https://www.blender.org), [NumPy](https://numpy.org) and [OpenVDB](https://www.openvdb.org), with help from Claude.

## Build it yourself

The whole car is made by the scripts in `source/`. From this folder:

```bash
blender -b --factory-startup --python source/build.py -- 0.0065 models/altroz.glb
blender -b --factory-startup --python source/build.py -- 0.009 models/altroz-light.glb light
blender -b --factory-startup --python source/build.py -- 0.0055 models/altroz.blend
```

The number is the mesh cell size in metres. A smaller number gives finer detail and a bigger file.

- `body.py` and `shape.json`: the body as one mathematical shape
- `car2.py` and `car.py`: lights, wheels, mirrors and cabin
- `masks/`: outlines of the windows, lights and trim
- `preview.py`: the pictures above

Fixes and better details are welcome. Open an issue or a pull request.
