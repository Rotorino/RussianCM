using Content.Client.Light;
using Robust.Client.Graphics;
using Robust.Shared.Enums;

namespace Content.Client.CMU14.Lighting;

/// <summary>
/// Adds material reflections before every entity, including small/hidden mobs and corpses. The normal
/// sprite renderer retains sole ownership of actor rendering and visibility. Resources belong to
/// the final overlay; this view never owns or disposes them a second time.
/// </summary>
public sealed class CinematicSurfaceLightingOverlay : Overlay
{
    private readonly CinematicLightingOverlay _owner;
    public override OverlaySpace Space => OverlaySpace.WorldSpaceBelowEntities;
    public override bool RequestScreenTexture => true;

    public CinematicSurfaceLightingOverlay(CinematicLightingOverlay owner)
    {
        _owner = owner;
        // Native AO and the later floor shadow pass attenuate these highlights.
        ZIndex = AfterLightTargetOverlay.ContentZIndex;
    }

    protected override bool BeforeDraw(in OverlayDrawArgs args) => _owner.Prepare(args, gatherSources: false);

    protected override void Draw(in OverlayDrawArgs args)
    {
        if (ScreenTexture != null)
            _owner.DrawSurfaces(args, ScreenTexture);
    }
}
