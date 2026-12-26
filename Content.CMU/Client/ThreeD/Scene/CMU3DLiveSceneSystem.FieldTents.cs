using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private const string TentPrefix = "CMU3DMapFieldTent";
    private readonly Dictionary<string, IReadOnlyList<CMU3DModelPart>> _fieldTents = new();
    private readonly record struct TentLayer(string State, string Section, int Count);
    private static readonly Dictionary<string, TentLayer[]> TentStyles = new()
    {
        ["Standard"] =
        [
            new("standard_frame", "StandardFrame", 1),
            new("standard_canvas", "StandardCanvas", 6),
            new("standard_roof", "StandardRoof", 9),
        ],
        ["Big"] =
        [
            new("big_frame", "BigFrame", 1),
            new("big_canvas", "BigCanvas", 7),
            new("big_roof", "BigRoof", 18),
        ],
        ["StandardCommand"] =
        [
            new("standard_frame", "StandardFrame", 1),
            new("standard_canvas", "StandardCanvas", 6),
            new("standard_roof", "StandardRoof", 9),
            new("cmd_standard_canvas", "CmdStandardCanvas", 1),
        ],
        ["StandardMedical"] =
        [
            new("standard_frame", "StandardFrame", 1),
            new("standard_canvas", "StandardCanvas", 6),
            new("standard_roof", "StandardRoof", 9),
            new("med_standard_canvas", "MedStandardCanvas", 1),
            new("med_standard_roof", "MedStandardRoof", 1),
        ],
        ["Extended"] =
        [
            new("standard_frame", "JoinedStandardFrame", 1),
            new("standard_canvas", "JoinedStandardCanvas", 6),
            new("extension_frame", "ExtensionFrame", 1),
            new("extension_canvas", "ExtensionCanvas", 3),
            new("standard_roof", "StandardRoof", 9),
            new("extension_roof", "ExtensionRoof", 13),
        ],
        ["ExtendedReq"] =
        [
            new("standard_frame", "JoinedStandardFrame", 1),
            new("standard_canvas", "JoinedStandardCanvas", 6),
            new("extension_frame", "ExtensionFrame", 1),
            new("extension_canvas", "ExtensionCanvas", 3),
            new("standard_roof", "StandardRoof", 9),
            new("extension_roof", "ExtensionRoof", 13),
            new("req_extension_roof", "ReqExtensionRoof", 1),
        ],
    };

    private void ClearTentLadders(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var (uid, bunk) in _hatSites)
        {
            if (!bunk.Exact || bunk.Model != "CMU3DRMCBedBunkGreen" ||
                Math.Abs(_transform.GetWorldRotation(uid).Theta) > .0001)
                continue;
            foreach (var (peer, tent) in _hatSites)
            {
                if (!tent.Exact || tent.Model != TentPrefix + "Standard" ||
                    Transform(uid).ParentUid != Transform(peer).ParentUid)
                    continue;
                var delta = bunk.Pivot - tent.Pivot;
                if (MathF.Abs(delta.X) >= .001f || MathF.Min(MathF.Abs(delta.Y), MathF.Abs(delta.Y + 1)) >= .001f)
                    continue;
                offsets.TryGetValue(uid, out var shift);
                offsets[uid] = shift - new Vector3(.004f, 0, 0);
                break;
            }
        }
    }

    private bool TryFieldTent(CMU3DSceneCatalog catalog, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = model.ID;
        if (!TentStyles.TryGetValue(model.ID[TentPrefix.Length..], out var recipe) ||
            !sprite.Visible || sprite.Offset != Vector2.UnitX || sprite.Scale != Vector2.One ||
            sprite.Rotation != Angle.Zero || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0)
            return false;
        // Camouflage and independent roof fade are owned by the original visualizers.
        var colors = new Color[recipe.Length];
        var index = 0;
        foreach (var entry in sprite.AllLayers)
        {
            if (entry is not SpriteComponent.Layer layer || index >= recipe.Length ||
                !layer.Visible || layer.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                layer.State.Name != recipe[index].State || !Snapshot(layer).IdentityTransform ||
                !CMU3DSourceReference.Matches(layer.ActualRsi?.Path.ToString(), model.ReferenceRsi) ||
                layer.DirOffset != SpriteComponent.DirectionOffset.None || layer.Texture != null ||
                layer.Shader != null || layer.CopyToShaderParameters != null)
                return false;
            colors[index++] = layer.Color;
            key += $":{layer.Color.ToHex()}:{layer.Color.A:R}";
        }
        if (index != recipe.Length)
            return false;
        if (_fieldTents.TryGetValue(key, out var cached))
        {
            parts = cached;
            return true;
        }
        var assembled = new List<CMU3DModelPart>(model.Parts);
        for (var i = 0; i < recipe.Length; i++)
        {
            var tint = colors[i];
            if (tint.A <= 0)
                continue;
            var layer = recipe[i];
            for (var j = 0; j < layer.Count; j++)
            {
                if (catalog.FieldTentSection($"{TentPrefix}{layer.Section}Part{j}") is not { } section ||
                    section.ReferenceState != layer.State || section.ReferenceRsi != model.ReferenceRsi)
                    return false;
                foreach (var p in section.Parts)
                {
                    assembled.Add(tint == Color.White ? p : new CMU3DModelPart
                    {
                        Label = p.Label, Min = p.Min, Max = p.Max,
                        Color = Color.ToSrgb(Color.FromSrgb(p.Color) * Color.FromSrgb(tint)).WithAlpha(tint.A),
                    });
                }
            }
        }
        parts = _fieldTents[key] = assembled;
        return true;
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? FieldTentSection(string id) => _models.GetValueOrDefault(id);
}
