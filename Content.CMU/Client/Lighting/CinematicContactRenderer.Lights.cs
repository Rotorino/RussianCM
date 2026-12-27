using System.Numerics;
using System.Runtime.InteropServices;
using Depth = Content.Shared.DrawDepth.DrawDepth;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    private readonly ShadowLightIndex _lampIndex = new();

    private void TrackLights()
    {
        if (!_frame.Controls.Direct || _casters.Count == 0)
            return;
        var sources = CollectionsMarshal.AsSpan(_frame.Sources);
        foreach (ref readonly var source in sources)
        {
            if (Casts(source))
                _lampIndex.Retain(source.Uid);
        }

        _lampIndex.Prune();
        for (var i = 0; i < sources.Length; i++)
        {
            ref readonly var source = ref sources[i];
            if (!Casts(source))
                continue;

            // Resolve the mesh, lamp base and radiometry once per light, independently
            // of how many sprites need this source in the current viewport.
            var mesh = _occlusion.GetMesh(source, _quality);
            var power = mesh.Valid
                ? source.Energy * source.Profile.Spill * CinematicLightingGeometry.ShadowLuminance(source.Color)
                : 0f;
            var from = source.Sprite?.DrawDepth == (int) Depth.Mobs ? source.EntityPosition : source.Position;
            var shape = new LampShape(source.Position, from, source.Radius, power,
                mesh.MountNormal, source.LuminousAxis, source.LuminousSpan, source.Profile.EmissionSize);
            _lampIndex.Update(source.Uid, i, shape, mesh.Edges);
        }
        _lampIndex.Finish();

        static bool Casts(in CinematicLightSource source) =>
            source.NativeEnergy > 0f && (!source.Profile.ProceduralEmission ||
                source.Profile.ID is "CMUFlareLight" or "CMUCabinLight" ||
                source.Profile.ID == "CMUVehicleOptics" && source.Mask == null);
    }

    private int FindLights(in Caster caster, in Pose pose, ulong nearby, Projection[] output)
    {
        var count = 0;
        var total = 0f;
        while (nearby != 0)
        {
            var i = ShadowLightIndex.Take(ref nearby);
            var lamp = _lampIndex[i];
            if (lamp.Uid == caster.Uid)
                continue;
            ref readonly var source = ref lamp.Shape;
            var delta = caster.Origin - source.Position;
            var distanceSq = delta.LengthSquared();
            var weight = CinematicLightingGeometry.ShadowWeight(distanceSq, source.Radius, source.Power);
            if (weight < 0.002f || source.MountNormal != Vector2.Zero && Vector2.Dot(delta, source.MountNormal) <= 0f)
                continue;

            // Test incoming light at its real offset, but project away from the base of
            // a tall lamp. Directly under the light it still fills other lamps' shadows.
            var away = caster.Origin - source.Base;
            var distance = away.Length();
            if (distanceSq <= 0.000001f || distance <= 0.001f)
            {
                total += weight;
                continue;
            }

            var ray = away / distance;
            var extent = pose.Solid
                ? CinematicLightingGeometry.SolidLength(distance, pose.PhysicalHeight)
                : CinematicLightingGeometry.ShadowLength(distance, pose.PhysicalHeight, pose.GroundReach);
            var reach = extent;
            var halfWidth = pose.Size.X * 0.5f;
            if (pose.Solid)
            {
                // Clip the far edge of the complete swept shape, not its top centre.
                var half = pose.SolidBounds.Size * 0.5f;
                var axis = Vector2.Abs(ray);
                reach += Vector2.Dot(pose.SolidBounds.Center, ray) + Vector2.Dot(half, axis) + 0.2f;
                halfWidth = Vector2.Dot(half, new Vector2(axis.Y, axis.X));
            }
            var free = CinematicLightingGeometry.ShadowReach(source.Position, caster.Origin,
                pose.Solid ? caster.Origin : pose.Foot, ray, reach, halfWidth, CollectionsMarshal.AsSpan(lamp.Edges));
            if (free <= 0f)
                continue;

            total += weight;
            weight *= distance * distance / (distance * distance + 0.16f);
            if (free < 0.012f || weight < 0.002f)
                continue;

            // Stable tie-break independent of camera-dependent source ranking.
            var index = count;
            while (index > 0)
            {
                ref readonly var previous = ref _lights[index - 1];
                if (previous.Strength > weight || previous.Strength == weight &&
                    _lampIndex[previous.Source].Uid.Id < lamp.Uid.Id)
                    break;
                index--;
            }
            if (index >= _lights.Length)
                continue;
            count = Math.Min(count + 1, _lights.Length);
            for (var j = count - 1; j > index; j--)
                _lights[j] = _lights[j - 1];
            var penumbra = CinematicLightingGeometry.ShadowPenumbra(ray, source.Axis,
                source.Span, source.HalfSize, distance, pose.Flat && !pose.Solid ? free : extent);
            _lights[index] = new Projection(i, ray, extent, free, weight, penumbra);
        }

        var cutoff = 0f;
        if (count == _lights.Length)
        {
            count--;
            cutoff = _lights[count].Strength;
        }
        var selected = 0;
        for (var i = 0; i < count; i++)
        {
            var light = _lights[i];
            var gain = CinematicLightingGeometry.ShadowStrength(light.Strength, total, cutoff);
            if (gain >= 0.002f)
                output[selected++] = light with { Strength = gain * Math.Clamp(pose.Strength / 0.32f, 0f, 1f) };
        }
        return selected;
    }
}
