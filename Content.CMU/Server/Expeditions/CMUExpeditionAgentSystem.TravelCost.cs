using System.Numerics;
using Content.Shared.CMU14.Expeditions;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Expeditions;

public sealed partial class CMUExpeditionAgentSystem
{
    private readonly record struct SquadPath(Vector2 Start, Vector2 End);

    // Take one snapshot per search in its coordinate frame. A teammate's next few metres
    // are useful for spreading out. Their entire mission route would block shared corridors.
    private List<SquadPath>? SquadPaths(EntityUid uid, CMUExpeditionAgentComponent agent, EntityUid frame)
    {
        if (agent.Squad == 0 || PlanFor(agent) is not { } plan)
            return null;

        List<SquadPath>? paths = null;
        foreach (var other in plan.Members)
        {
            if (other == uid || !TryComp<CMUExpeditionAgentComponent>(other, out var buddy)
                || buddy.State is CMUExpeditionAgentState.Disabled or CMUExpeditionAgentState.Incapacitated
                || !LocalSquadMember(uid, agent, other, buddy))
                continue;

            var origin = _transform.GetMapCoordinates(other);
            var start = _transform.ToCoordinates(frame, origin).Position;
            var end = start;
            if (buddy.TrafficActiveUntil > _timing.CurTime && buddy.TrafficGoal is { } goal
                && Exists(goal.EntityId) && Transform(goal.EntityId).MapID == origin.MapId)
            {
                var offset = _transform.ToCoordinates(frame, _transform.ToMapCoordinates(goal)).Position - start;
                end += offset.LengthSquared() > 16 ? Vector2.Normalize(offset) * 4 : offset;
            }

            paths ??= new List<SquadPath>();
            paths.Add(new SquadPath(start, end));
            if (paths.Count == 11)
                break;
        }
        return paths;
    }

    private static float SquadPathCost(List<SquadPath>? paths, Vector2 point)
    {
        if (paths == null)
            return 0;

        var cost = 0f;
        foreach (var path in paths)
            cost += CMUCornerResponsePolicy.LaneCost(point, path.Start, path.End, 1.5f, 1.3f);
        return Math.Min(3, cost);
    }

    // Cover selection and tactical A* must price the same approach. Only observed positions
    // contribute. Evaluate incoming shots in their direction of travel for one-way cover.
    private float CombatTravelCost(EntityUid uid, CMUExpeditionAgentComponent agent, EntityCoordinates point,
        List<SquadPath>? paths, bool investigating)
    {
        var location = _transform.ToMapCoordinates(point);
        var exposure = 0f;
        if (agent.LastSeen is { } threat && _timing.CurTime < agent.ForgetAt
            && RayClear(uid, _transform.ToMapCoordinates(threat), location, shelter: true))
            exposure = (2 + agent.Stress * 3 + (1 - agent.Aggression)) * agent.LearnedDangerCost;

        foreach (var other in agent.VisibleThreats)
        {
            if (exposure >= 6)
                break;
            if (agent.LastSeen is { } current && _transform.InRange(current, other, 1))
                continue;
            if (RayClear(uid, _transform.ToMapCoordinates(other), location, shelter: true))
                exposure += 2;
        }
        exposure = Math.Min(6, exposure);
        if (investigating)
            exposure *= agent.ContactFromRadio ? 0.15f : 0.3f;

        var melee = agent.MeleeThreats.Count == 0 ? 0 :
            Math.Clamp(agent.MeleeStandoffRange - MeleeClearance(agent, point), 0, 4);
        return exposure + melee + SquadPathCost(paths, point.Position);
    }
}
