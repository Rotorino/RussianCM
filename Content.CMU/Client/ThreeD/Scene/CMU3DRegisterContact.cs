using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Keep the register case clear of the fixed sliding-door track on a shared counter.</summary>
internal sealed class CMU3DRegisterContact
{
    private readonly record struct Entry(EntityUid Uid, Vector2 Pivot, float Yaw);
    private readonly List<Entry> _registers = [];
    private readonly List<Entry> _doors = [];
    private readonly List<Entry> _tables = [];

    public void Add(EntityUid uid, string model, Vector2 pivot, float yaw)
    {
        var entry = new Entry(uid, pivot, yaw);
        switch (model)
        {
            case "CMU3DMapTillEast":
                _registers.Add(entry);
                break;
            case "CMU3DWindoor":
                _doors.Add(entry);
                break;
            case "CMU3DPrisonTable":
                _tables.Add(entry);
                break;
        }
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        if (_registers.Count == 0 || _doors.Count == 0 || _tables.Count == 0)
            return;

        foreach (var till in _registers)
        {
            var aligned = _doors.Where(d => Vector2.Distance(till.Pivot, d.Pivot) <= .001f &&
                MathF.Abs(MathF.IEEERemainder(d.Yaw - till.Yaw + MathF.PI / 2, MathF.Tau)) <= .001f).ToList();
            if (aligned.Count == 0)
                continue;

            var parts = boxes.Where(b => b.Source == till.Uid).ToList();
            if (parts.Count == 0)
                continue;
            var bottom = parts.Min(b => b.Center.Z - b.AxisAlignedHalfSize.Z);
            var top = parts.Max(b => b.Center.Z + b.AxisAlignedHalfSize.Z);
            if (!_tables.Any(t => Vector2.Distance(till.Pivot, t.Pivot) <= .001f &&
                    boxes.Any(b => b.Source == t.Uid && MathF.Abs(b.Center.Z + b.AxisAlignedHalfSize.Z - bottom) <= .01f)) ||
                !aligned.Any(d => boxes.Any(b => b.Source == d.Uid && b.Center.Z + b.AxisAlignedHalfSize.Z > bottom &&
                    b.Center.Z - b.AxisAlignedHalfSize.Z < top)))
                continue;

            // The rear casting reaches .40625 and the inner track starts at .36.
            // Use the same translation in either drawer state so the case stays still.
            var offset = new Vector3(MathF.Cos(till.Yaw), MathF.Sin(till.Yaw), 0) * .05f;
            for (var i = 0; i < boxes.Count; i++)
            {
                var box = boxes[i];
                if (box.Source == till.Uid)
                    boxes[i] = box with { Center = box.Center + offset };
            }
        }
    }
}
