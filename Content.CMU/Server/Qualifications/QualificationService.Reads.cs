using System;
using System.Linq;
using System.Threading;
using Content.Shared._RuCM.Qualifications;

namespace Content.Server._RuCM.Qualifications;

public sealed partial class QualificationService
{
    public QualificationAuthority GetAuthority(TrainingContext context, bool administrator, bool currentParticipant,
        Guid? verifiedInitiator = null, bool inLobby = false)
    {
        // The published store is copy-on-write. Read one version without copying unrelated player history.
        var cache = Volatile.Read(ref _cache);
        return new(context, administrator, cache.Management.Contains(context.Actor),
            currentParticipant && cache.OfficerJobs.Contains(context.Job),
            currentParticipant && cache.CommandingOfficerJobs.Contains(context.Job),
            currentParticipant, verifiedInitiator, inLobby);
    }

    public bool IsActiveInstructor(Guid player) =>
        QualificationRules.GetInstructorRank(false, Volatile.Read(ref _cache).Instructors.GetValueOrDefault(player)) != null;

    public bool IsManager(Guid player) => Volatile.Read(ref _cache).Management.Contains(player);

    public bool HasNoRequirements(string job) =>
        (_loaded ? Volatile.Read(ref _cache) : _seed).Roles.GetValueOrDefault(job) is
            { MinimumLevel: MilitaryLevel.None, Professional.Count: 0 } && !QualificationRules.IsDrillInstructor(job);

    public bool IsJobAllowed(Guid player, string job, bool administrator = false)
    {
        var cache = Volatile.Read(ref _cache);
        cache.Players.TryGetValue(player, out var state);
        cache.Instructors.TryGetValue(player, out var instructor);
        cache.Roles.TryGetValue(job, out var requirement);
        var management = administrator || cache.Management.Contains(player);
        // Old stores may omit instructor roles. The mandatory rank/accreditation gate still applies.
        if (requirement == null && QualificationRules.IsDrillInstructor(job))
            return QualificationRules.EffectiveLevel(state) >= MilitaryLevel.Sergeant
                && QualificationRules.HasInstructorAccreditation(job, instructor, management);
        return QualificationRules.IsJobAllowed(state, requirement, instructor, management);
    }

    public string? GetDefinitionName(string id) =>
        Volatile.Read(ref _cache).Definitions.TryGetValue(id, out var definition) ? definition.Name : null;

    public Guid? GetSuspensionInitiator(Guid id) =>
        Volatile.Read(ref _cache).Suspensions.SingleOrDefault(s => s.Id == id)?.Initiator.Actor;

    public PlayerTrainingState? PlayerSnapshot(Guid id)
    {
        var cache = Volatile.Read(ref _cache);
        if (!cache.Players.TryGetValue(id, out var player))
            return null;
        return ClonePlayer(player);
    }
}
