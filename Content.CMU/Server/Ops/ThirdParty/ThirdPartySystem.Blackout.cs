using Content.Server.GameTicking;
using Content.Shared.Popups;

namespace Content.Server.CMU14.Ops.ThirdParty;

public sealed partial class ThirdPartySystem
{
    private TimeSpan _blackoutUntil;
    private bool IsColonyFall => (EntityManager.System<GameTicker>().CurrentPreset?.ID ??
                                  _auRoundSystem.SelectedPreset?.ID) == "ColonyFall";

    public void BeginJoeBlackout()
    {
        if (IsColonyFall)
            _blackoutUntil = _timing.CurTime + TimeSpan.FromMinutes(15);
    }

    public bool ReinforcementsBlocked(EntityUid user)
    {
        if (_timing.CurTime >= _blackoutUntil)
            return false;

        var seconds = (int) Math.Ceiling((_blackoutUntil - _timing.CurTime).TotalSeconds);
        EntityManager.System<SharedPopupSystem>().PopupEntity(
            Loc.GetString("cmu-reinforcement-blackout", ("seconds", seconds)), user, user);
        return true;
    }
}
