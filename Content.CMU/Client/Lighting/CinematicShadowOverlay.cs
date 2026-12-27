using Robust.Client.Graphics;
using Robust.Shared.Enums;
using DrawDepth = Content.Shared.DrawDepth.DrawDepth;

namespace Content.Client.CMU14.Lighting;

/// <summary>Darken the completed floor, including water and floor sprites, before any body is drawn.</summary>
public sealed class CinematicShadowOverlay : Overlay
{
    private readonly CinematicLightingOverlay _owner;
    public override OverlaySpace Space => OverlaySpace.WorldSpaceEntities;

    public CinematicShadowOverlay(CinematicLightingOverlay owner)
    {
        _owner = owner;
        // Clyde draws an equal-Z overlay immediately before the first sprite at this depth.
        ZIndex = (int) DrawDepth.DeadMobs;
    }

    protected override bool BeforeDraw(in OverlayDrawArgs args) =>
        _owner.Prepare(args, gatherSources: false, shadows: true);

    protected override void Draw(in OverlayDrawArgs args) => _owner.DrawShadows(args);
}
