using Content.Shared._RMC14.Marines;
using Content.Shared.CMU14.Threats.Mobs.CLF; // CMU14 (RuMC)
using Robust.Client.Graphics;

namespace Content.Client._RMC14.Marines;

public sealed partial class MarineSystem : SharedMarineSystem
{
    [Dependency] private IOverlayManager _overlays = default!;

    public override void Initialize()
    {
        base.Initialize();

        _overlays.AddOverlay(new MarineOverlay());
    }

    // CMU14 method (RuMC): a captured HUD or a shared civilian faction does not grant cell membership.
    public bool CanSeeSquadMarkers(EntityUid? viewer, EntityUid target)
        => !HasComp<CLFMemberComponent>(target) || HasComp<CLFMemberComponent>(viewer);
}
