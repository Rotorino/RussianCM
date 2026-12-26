using System.Numerics;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private void FitTentSites(Dictionary<EntityUid, Vector3> offsets)
    {
        var edges = new Dictionary<EntityUid, Vector4>();
        var gathered = new HashSet<EntityUid>();
        var showers = new HashSet<EntityUid>();

        void Move(EntityUid uid, Vector3 delta)
        {
            offsets.TryGetValue(uid, out var current);
            offsets[uid] = current + delta;
        }

        foreach (var (uid, tent) in _hatSites)
        {
            if (!tent.Exact || !tent.Model.StartsWith(TentPrefix, StringComparison.Ordinal))
                continue;
            var style = tent.Model[TentPrefix.Length..];
            var right = style == "Big" ? 1.5f : style.StartsWith("Extended", StringComparison.Ordinal) ? 2.5f : .5f;
            var deck = 0;
            var glasses = 0;
            var desk = false;
            var grid = Transform(uid).ParentUid;
            foreach (var (peer, item) in _hatSites)
            {
                var dx = item.Pivot.X - tent.Pivot.X;
                var dy = item.Pivot.Y - tent.Pivot.Y;
                if (!item.Exact || MathF.Abs(dx) > 3 || MathF.Abs(dy) > 3 || Transform(peer).ParentUid != grid)
                    continue;
                switch (item.Model)
                {
                    case "CMU3DWallShower":
                        if (right == .5f && MathF.Abs(dx - 1) < .001f && dy is > -1.001f and < .001f &&
                            Math.Abs(_transform.GetWorldRotation(peer).Theta - Math.PI / 2) < .001)
                            showers.Add(peer);
                        break;
                    case "CMU3DPrisonCatwalk" when style == "Big":
                        deck |= (dx, dy) switch
                        {
                            (-1, 0) => 1, (1, 0) => 2, (-1, -1) => 4, (-1, -2) => 8, (0, -2) => 16, _ => 0
                        };
                        break;
                    case "CMU3DMapEngineeringStockCMUInflatableWallFolded1" when style == "Big":
                        if (MathF.Abs(dx) < 1.18f && dy is > .28f and < .32f)
                            Move(peer, new(0, -.008f, 0));
                        break;
                    case "CMU3DCMBeakerLargeMedicalSmallCloud" when style == "Extended":
                        if (MathF.Abs(dy - .5f) < .001f && MathF.Abs(dx - 1) < .2f)
                            glasses |= MathF.Round(dx, 3) switch { .875f => 1, 1.125f => 2, _ => 4 };
                        break;
                    case "CMU3DLightVines" or "CMU3DHeavyVines":
                        if (dy is > -2.001f and < .001f && MathF.Abs(dx + 2) < .001f)
                            edges[peer] = new(item.Model == "CMU3DLightVines" ? .010f : .034f, 0, 0, 0);
                        break;
                    case "CMU3DSteelTable" or "CMU3DMapCMTableWooden" or "CMU3DFancyWoodTable" or
                        "CMU3DPoorWoodTable" or "CMU3DPrisonTable" or "CMU3DBlackDesk" or
                        "CMU3DMapStationBed" or "CMU3DShopCabinetAU14ShopkeeperVendor" or
                        "CMU3DStrataHandrail" or "CMU3DDirectionalReinforcedWindow" or "CMU3DMapHandwearCMHandsLatex":
                        if (dx <= -1.001f || dx >= right || dy is <= -2.001f or >= .001f)
                            break;
                        desk |= item.Model == "CMU3DBlackDesk" && MathF.Abs(dx - 1) + MathF.Abs(dy) < .001f;
                        var limits = new Vector4(
                            MathF.Abs(dx - right + .5f) < .001f ? .004f : 0,
                            MathF.Abs(dy) < .001f ? .011f : 0,
                            MathF.Abs(dx + 1) < .001f ? .004f : 0,
                            item.Model == "CMU3DDirectionalReinforcedWindow" && MathF.Abs(dy + 2) < .001f ? .015f : 0);
                        if (limits != Vector4.Zero)
                            edges[peer] = limits;
                        break;
                }
            }
            if (deck == 31)
                Move(uid, new(0, 0, .0355f));
            if (desk && glasses == 3)
                gathered.Add(uid);
        }

        for (var i = 0; i < _boxes.Count; i++)
        {
            var box = _boxes[i];
            if (box.Source is not { } uid || !_hatSites.TryGetValue(uid, out var site))
                continue;
            var delta = box.Center - new Vector3(site.Pivot, 0);
            if (showers.Contains(uid))
            {
                // Turn the east-facing shower around the tent wall, keeping its bracket at the seam.
                static float Mount(float x) => x - Math.Clamp((x - .501f) * .16f, 0, .016f);
                var inner = Mount(-delta.X - box.HalfSize.Y);
                var outer = Mount(-delta.X + box.HalfSize.Y);
                _boxes[i] = box with
                {
                    Center = box.Center + new Vector3((inner + outer) * .5f - delta.X - 1, -2 * delta.Y, 0),
                    HalfSize = new(box.HalfSize.X, (outer - inner) * .5f, box.HalfSize.Z),
                    Yaw = box.Yaw - MathF.PI
                };
            }
            else if (gathered.Contains(uid))
            {
                if (delta.Y - box.HalfSize.Y >= .489f && delta.X - box.HalfSize.X < 1.4f &&
                    delta.X + box.HalfSize.X > .6f && delta.Z + box.HalfSize.Z <= 2.00001f)
                    _boxes[i] = box with
                    {
                        Center = new(box.Center.X, box.Center.Y, 1.30f + .35f * box.Center.Z),
                        HalfSize = new(box.HalfSize.X, box.HalfSize.Y, .35f * box.HalfSize.Z)
                    };
            }
            else if (edges.TryGetValue(uid, out var limits))
            {
                _boxes[i] = FitTentEdge(box, delta, limits);
            }
        }
    }

    private static CMU3DSceneBox FitTentEdge(CMU3DSceneBox box, Vector3 delta, Vector4 limits)
    {
        var quarter = MathF.Round(box.Yaw * 2 / MathF.PI);
        if (MathF.Abs(box.Yaw - quarter * MathF.PI / 2) > .0001f)
            return box;
        static float Fit(float p, float positive, float negative) =>
            p > .40f ? .40f + (p - .40f) * (1 - positive * 10) :
            p < -.40f ? -.40f + (p + .40f) * (1 - negative * 10) : p;
        var swap = ((int)quarter & 1) != 0;
        var rx = swap ? box.HalfSize.Y : box.HalfSize.X;
        var ry = swap ? box.HalfSize.X : box.HalfSize.Y;
        var left = Fit(delta.X - rx, limits.X, limits.Z);
        var right = Fit(delta.X + rx, limits.X, limits.Z);
        var bottom = Fit(delta.Y - ry, limits.Y, limits.W);
        var top = Fit(delta.Y + ry, limits.Y, limits.W);
        var hx = (right - left) * .5f;
        var hy = (top - bottom) * .5f;
        return box with
        {
            Center = box.Center + new Vector3((right + left) * .5f - delta.X, (top + bottom) * .5f - delta.Y, 0),
            HalfSize = new(swap ? hy : hx, swap ? hx : hy, box.HalfSize.Z)
        };
    }
}
