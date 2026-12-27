using Content.Client.CMU14.ZLevels.Core;
using Content.Shared._RuMC14.Input;
using Content.Shared._RuMC14.ZLevels.LookDepth;
using Content.Shared.CMU14.ZLevels.Vehicles;
using Content.Shared.CMU14.ZLevels.Core.Components;
using Content.Shared.Popups;
using Robust.Client.Graphics;
using Robust.Client.UserInterface.CustomControls;
using Robust.Client.Input;
using Robust.Client.Player;
using Robust.Shared.Configuration;
using Robust.Shared.Input.Binding;

namespace Content.Client._RuMC14.ZLevels.LookDepth;

public sealed class RuMCZLevelLookDepthClientSystem : EntitySystem
{
    [Dependency] private IConfigurationManager _cfg = default!;
    [Dependency] private IEyeManager _eye = default!;
    [Dependency] private IInputManager _input = default!;
    [Dependency] private IPlayerManager _player = default!;
    [Dependency] private RuMCZLevelLookDepthSystem _lookDepth = default!;
    [Dependency] private SharedPopupSystem _popup = default!;
    [Dependency] private CMUVehicleZViewSystem _vehicleView = default!;

    public override void Initialize()
    {
        base.Initialize();

        CommandBinds.Builder
            .Bind(RuMCKeyFunctions.RuMCLookLevelUp, InputCmdHandler.FromDelegate(_ => TryStep(true)))
            .Bind(RuMCKeyFunctions.RuMCLookLevelDown, InputCmdHandler.FromDelegate(_ => TryStep(false)))
            .Register<RuMCZLevelLookDepthClientSystem>();
    }

    public override void Shutdown()
    {
        base.Shutdown();
        CommandBinds.Unregister<RuMCZLevelLookDepthClientSystem>();
    }

    /// <summary>
    /// Wheel with the wheel key held, main viewport only.
    /// </summary>
    public bool TryScroll(IViewportControl viewport, float delta)
    {
        return delta != 0 && viewport == _eye.MainViewport && IsWheelKeyHeld() && TryStep(delta > 0);
    }

    /// <summary>
    /// A hull is drawn with its crewman's depth.
    /// </summary>
    public int GetRenderDepth(EntityUid viewEntity)
    {
        var source = _player.LocalEntity is { } local && _vehicleView.GetViewSource(local) == viewEntity
            ? local
            : viewEntity;

        return _lookDepth.GetLookUpDepth(source);
    }

    private bool TryStep(bool up)
    {
        if (_player.LocalEntity is not { } local || !TryComp<CMUZLevelViewerComponent>(local, out var viewer))
            return false;

        // nothing to lower while not looking up
        if (!up && !viewer.LookUp)
            return true;

        // the server does not know how deep this client draws
        if (up && viewer.LookUp && _lookDepth.GetLookUpDepth(local) >= Math.Max(1, CMUZRenderSettings.Depth(_cfg)))
        {
            _popup.PopupClient(Loc.GetString("rumc-zlevel-look-depth-max"), local, local, PopupType.SmallCaution);
            return true;
        }

        RaisePredictiveEvent(new RuMCZLevelLookDepthEvent(up));
        return true;
    }

    // the wheel keys are read directly
    private bool IsWheelKeyHeld()
    {
        foreach (var binding in _input.GetKeyBindings(RuMCKeyFunctions.RuMCLookLevelWheel))
        {
            if (binding.BaseKey != Keyboard.Key.Unknown &&
                IsHeld(binding.BaseKey) && IsHeld(binding.Mod1) && IsHeld(binding.Mod2) && IsHeld(binding.Mod3))
                return true;
        }

        return false;
    }

    private bool IsHeld(Keyboard.Key key)
    {
        return key == Keyboard.Key.Unknown || _input.IsKeyDown(key);
    }
}
