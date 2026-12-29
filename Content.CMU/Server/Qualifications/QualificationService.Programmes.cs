using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Content.Shared._RuCM.Qualifications;

namespace Content.Server._RuCM.Qualifications;

public sealed partial class QualificationService
{
    private static void RemoveEnlistedRequirements(QualificationStore store)
    {
        store.Definitions.Remove(QualificationRules.RetiredEnlisted);
        store.MigrationGroups.Remove(QualificationRules.RetiredEnlisted);
        foreach (var role in store.Roles.Values)
        {
            if ((int) role.MinimumLevel == 1)
                role.MinimumLevel = MilitaryLevel.None;
            role.Professional.Remove(QualificationRules.RetiredEnlisted);
        }
    }

    private async Task<QualificationStore> UpgradeTrainingProgrammes(QualificationStore current)
    {
        const string migration = "govfor-open-riflemen-v1";
        const string retired = QualificationRules.RetiredEnlisted;
        var legacy = current.Definitions.ContainsKey(retired) || current.MigrationGroups.ContainsKey(retired)
            || current.Roles.Values.Any(r => (int) r.MinimumLevel == 1 || r.Professional.Contains(retired))
            || current.Suspensions.Any(s => s.Qualification == retired && s.Status is "active" or "pending");
        var upgradeLeader = _seed.Definitions.TryGetValue("squad_leader", out var squadLeader)
            && !current.Migrations.Contains("govfor-enlisted-and-squad-leader-v1")
            && !current.Migrations.Contains(migration) && (legacy || !current.Definitions.ContainsKey("squad_leader"));
        if (!legacy && !upgradeLeader)
            return current;

        var next = CloneForMutation(current);
        RemoveEnlistedRequirements(next);
        if (upgradeLeader)
        {
            // Servers upgrading from before squad-leader training still need that separate programme.
            next.Definitions.TryAdd("squad_leader", squadLeader!);
            foreach (var seedRole in _seed.Roles.Values.Where(role => role.Professional.Contains("squad_leader")))
            {
                if (next.Roles.TryGetValue(seedRole.JobId, out var role) && role.MinimumLevel == MilitaryLevel.Sergeant)
                {
                    role.MinimumLevel = seedRole.MinimumLevel;
                    role.Professional.Add("squad_leader");
                }
            }
        }

        // Keep historical grants and completions in storage. No retired suspension can be confirmed later.
        var now = DateTimeOffset.UtcNow;
        foreach (var entry in next.Suspensions.Where(s => s.Qualification == retired && s.Status is "active" or "pending"))
        {
            entry.Status = "resolved";
            entry.ResolutionReason = migration;
            entry.ResolvedAt = now;
            if (next.Players.TryGetValue(entry.Target, out var player))
                next.Players[entry.Target] = ClonePlayer(player);
        }
        next.Migrations.Add(migration);
        next.Audit.Add(new(Guid.NewGuid(), "TrainingProgrammeDefaults", Guid.Empty, null, now, 0,
            "schema-upgrade", JsonSerializer.Serialize(current.Definitions.GetValueOrDefault(retired)),
            "", "Retire enlisted training and open rifleman jobs", migration));
        next.Revision++;
        await PersistChanges(next, current);
        return next;
    }
}
