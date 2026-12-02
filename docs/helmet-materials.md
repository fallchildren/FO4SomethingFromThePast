# Helmet interior materials

The helmet interior uses layered colour, normal, material and height textures.
Metal, leather and painted surfaces have separate authored responses. Boundary
anti-aliasing preserves interior texture detail while smoothing colour, coverage,
normal and material transitions.

## Lighting and reflections

Direct lighting uses Fallout 4-style specular strength and smoothness inputs.
Ambient visibility attenuates shaded regions. Height data provides local surface
shadowing; it does not represent a complete three-dimensional helmet shell.

A low diffuse readability contribution remains in darkness. Specular surfaces
also receive a faint authored cubemap contribution, modulated by material
properties and ambient visibility. This is not a live capture of the surrounding
room, and reflection features need not correspond to individual visible lamps.

The current directional visibility reduction is approximate. Glass adaptation
is independent of the interior material response.

## Known limitation: lighting consistency

The helmet interior can respond differently from the native first-person weapon
under the same apparent room lighting. The most concerning case is close to an
illuminated wall, where their relative brightness and directional response can
appear inconsistent. Ceiling-light views also expose differences between upper
and lower interior surfaces.

The cause is not established. Relevant distinctions include selected light
sources, camera-local versus surface-local attenuation, coordinate and normal
conventions, and approximate visibility reduction. A visible emissive fixture is
not necessarily colocated with the engine light illuminating nearby surfaces.
This limitation must not be addressed merely by raising global ambient light.
