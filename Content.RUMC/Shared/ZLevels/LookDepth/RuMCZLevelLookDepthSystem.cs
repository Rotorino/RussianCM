using Content.Shared.CMU14.ZLevels.Vehicles;
using Content.Shared.CMU14.ZLevels;
using Content.Shared.CMU14.ZLevels.Core.Components;
using Content.Shared.CMU14.ZLevels.Core.EntitySystems;
using Content.Shared.Popups;
using Robust.Shared.Configuration;
using Robust.Shared.Network;
using Robust.Shared.Player;

namespace Content.Shared._RuMC14.ZLevels.LookDepth;

/// <summary>
/// Steps the look-up view one level at a time instead of showing every open level above.
/// </summary>
public sealed class RuMCZLevelLookDepthSystem : EntitySystem
{
    [Dependency] private IConfigurationManager _cfg = default!;
    [Dependency] private INetManager _net = default!;
    [Dependency] private SharedPopupSystem _popup = default!;
    [Dependency] private SharedTransformSystem _transform = default!;
    [Dependency] private CMUSharedZLevelsSystem _zLevels = default!;
    [Dependency] private CMUVehicleZViewSystem _vehicleView = default!;

    private EntityQuery<RuMCZLevelLookDepthComponent> _depthQuery;
    private EntityQuery<CMUZLevelViewerComponent> _viewerQuery;

    public override void Initialize()
    {
        base.Initialize();

        _depthQuery = GetEntityQuery<RuMCZLevelLookDepthComponent>();
        _viewerQuery = GetEntityQuery<CMUZLevelViewerComponent>();

        SubscribeAllEvent<RuMCZLevelLookDepthEvent>(OnLookDepth);
        SubscribeLocalEvent<PlayerAttachedEvent>(OnPlayerAttached);
        SubscribeLocalEvent<RuMCZLevelLookDepthComponent, CMUZLevelLookUpEnabledEvent>(OnLookUpEnabled);
    }

    public int GetLookUpDepth(EntityUid viewer)
    {
        return _depthQuery.TryComp(viewer, out var comp) ? comp.Depth : 1;
    }

    /// <summary>
    /// Highest level the shooter may shoot at. Unlimited without a chosen depth.
    /// </summary>
    public int GetShotDepthLimit(EntityUid shooter)
    {
        return _depthQuery.TryComp(shooter, out var comp) ? comp.Depth : int.MaxValue;
    }

    /// <summary>
    /// Look up depth of a crewman seeing through this hull, else 0.
    /// </summary>
    public int GetCrewLookUpDepth(EntityUid user, EntityUid hull)
    {
        return user != hull &&
            _viewerQuery.TryComp(user, out var viewer) && viewer.LookUp &&
            _vehicleView.GetViewSource(user) == hull
            ? GetLookUpDepth(user)
            : 0;
    }

    // given up front so the client can predict the depth from the first step
    private void OnPlayerAttached(PlayerAttachedEvent ev)
    {
        if (_net.IsServer)
            EnsureComp<RuMCZLevelLookDepthComponent>(ev.Entity);
    }

    private void OnLookUpEnabled(Entity<RuMCZLevelLookDepthComponent> ent, ref CMUZLevelLookUpEnabledEvent args)
    {
        SetDepth(ent, 1);
        RaiseDepthChanged(ent);
    }

    private void OnLookDepth(RuMCZLevelLookDepthEvent ev, EntitySessionEventArgs args)
    {
        if (args.SenderSession.AttachedEntity is not { } user ||
            !_viewerQuery.TryComp(user, out var viewer))
        {
            return;
        }

        if (!viewer.LookUp)
        {
            if (ev.Up && _zLevels.TryEnableLookUp((user, viewer)))
                PopupDepth(user, 1);

            return;
        }

        var open = GetOpenDepth(user);
        // stored depth can exceed the open column after moving
        var depth = Math.Min(GetLookUpDepth(user), open);
        if (!ev.Up && depth <= 1)
        {
            if (_zLevels.TryDisableLookUp(user))
                _popup.PopupClient(Loc.GetString("cmu-zlevel-look-up-disabled"), user, user, PopupType.Small);

            return;
        }

        if (ev.Up && depth >= open)
        {
            _popup.PopupClient(Loc.GetString("rumc-zlevel-look-depth-max"), user, user, PopupType.SmallCaution);
            return;
        }

        depth += ev.Up ? 1 : -1;
        SetDepth(user, depth);
        RaiseDepthChanged(user);
        PopupDepth(user, depth);
    }

    private void PopupDepth(EntityUid user, int depth)
    {
        _popup.PopupClient(Loc.GetString("rumc-zlevel-look-depth", ("depth", depth)), user, user, PopupType.Small);
    }

    private int GetOpenDepth(EntityUid user)
    {
        var xform = Transform(_vehicleView.GetViewSource(user));
        if (xform.MapUid is not { } map)
            return 0;

        var max = Math.Max(1, _cfg.GetCVar(CMUZLevelsCVars.MaxRenderDepth));
        return _zLevels.GetOpenUpperShotViewDepth(map, _transform.GetWorldPosition(xform), max);
    }

    private void RaiseDepthChanged(EntityUid user)
    {
        var ev = new RuMCZLevelLookDepthChangedEvent();
        RaiseLocalEvent(user, ref ev);

        // the hull loads levels for its crew
        var source = _vehicleView.GetViewSource(user);
        if (source != user)
            RaiseLocalEvent(source, ref ev);
    }

    private void SetDepth(EntityUid user, int depth)
    {
        if (!_depthQuery.TryComp(user, out var comp) || comp.Depth == depth)
            return;

        comp.Depth = depth;
        Dirty(user, comp);
    }
}
