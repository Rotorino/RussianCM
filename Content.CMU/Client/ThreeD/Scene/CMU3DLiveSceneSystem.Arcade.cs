using System.Linq;
using System.Numerics;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryArcadeParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model, float yaw,
        out IReadOnlyList<CMU3DModelPart> parts, out string key, out Vector2 offset)
    {
        parts = [];
        key = string.Empty;
        offset = Vector2.Zero;
        if (!sprite.Visible || sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            !_sprites.LayerMapTryGet((uid,sprite),"computerLayerBody",out var bi,false) || bi!=0 ||
            !_sprites.LayerMapTryGet((uid,sprite),"computerLayerScreen",out var si,false) || si!=1 ||
            !_sprites.LayerMapTryGet((uid,sprite),WiresVisualLayers.MaintenancePanel,out var pi,false) || pi!=2 ||
            !_sprites.TryGetLayer((uid,sprite),bi,out var body,false) || !body.Visible || body.State.Name!="arcade" ||
            !_sprites.TryGetLayer((uid,sprite),si,out var screen,false) || screen.State.Name!=model.ReferenceState ||
            !_sprites.TryGetLayer((uid,sprite),pi,out var panel,false) || panel.State.Name!="panel")
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer!=body && layer!=screen && layer!=panel)
            {
                if (layer.Visible && (layer.Texture!=null || layer.RsiState.IsValid))
                    return false;
                continue;
            }
            if (layer is not SpriteComponent.Layer actual || actual.ActualState?.RsiDirections!=RsiDirectionType.Dir4 ||
                actual.Color!=Color.White || actual.Texture!=null || actual.Scale!=Vector2.One ||
                actual.Offset!=Vector2.Zero || actual.Rotation!=Angle.Zero || actual.DirOffset!=SpriteComponent.DirectionOffset.None ||
                actual.CopyToShaderParameters!=null || (actual.Shader!=null || actual.ShaderPrototype!=null) &&
                !(actual==screen && actual.ShaderPrototype=="unshaded") ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)actual).ActualRsi?.Path.ToString(),model.ReferenceRsi))
                return false;
        }
        var selected = screen.Visible ? screen : body;
        var state = model.SpriteStates[selected.State.Name!];
        var frame = selected.AnimationFrame;
        if (selected.ActualState?.DelayCount!=state.Frames.Count || frame<0 || frame>=state.Frames.Count)
            return false;
        parts = state.Frames[frame].Parts;
        var unlit = screen.ShaderPrototype=="unshaded";
        if (screen.Visible && !unlit)
            parts = parts.Select(p => p.Label=="game screen"
                ? new CMU3DModelPart { Label=p.Label, Min=p.Min, Max=p.Max, Color=p.Color, Surface=p.Surface, SurfaceAxis=p.SurfaceAxis }
                : p).ToArray();
        if (panel.Visible)
            parts = [..parts,..model.SpriteStates["panel"].Frames[0].Parts.Where(p => p.Label=="service panel")];
        key = $"{model.ID}:{selected.State.Name}:{frame}:{unlit}:{panel.Visible}";
        if ((((int)MathF.Floor(yaw/(MathF.PI/2)+.5f))&3)==3)
            offset=CMU3DSpriteAppearance.RotateOffset(new Vector2(0,-1f/32),yaw);
        return true;
    }
}
