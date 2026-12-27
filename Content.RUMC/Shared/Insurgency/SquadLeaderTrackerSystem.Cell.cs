using Content.Shared._RMC14.Marines.Squads;

namespace Content.Shared._RMC14.Tracker.SquadLeader;

public sealed partial class SquadLeaderTrackerSystem
{
    // Succession changes the squad leader without removing and re-adding the squad's members.
    public void RuMCRefreshCell(Entity<SquadTeamComponent> squad)
    {
        SyncFireteams(squad.AsNullable());
        CMUPointTrackersAtFireteamLeaders(squad.Comp);
        Dirty(squad);
    }
}
