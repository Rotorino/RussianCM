using Content.Server.CMU14.Round;
using Content.Shared.Roles;
using Robust.Shared.Prototypes;

namespace Content.Server._RuMC14.WorkingJoe;

public static class RuMCDzhoAssignment
{
    private const string GovforJob = "AU14JobGOVFORWorkingJoe";
    private const string OpforJob = "AU14JobOPFORWorkingJoe";
    private const int Slots = 3;

    public static EntProtoId ResolveBody(PlatoonSpawnRuleSystem rules, string? job, EntProtoId fallback)
    {
        return job switch
        {
            GovforJob when IsEligible(rules.SelectedGovforPlatoon?.ID) => "RuMCMobDzhoAutomaton",
            OpforJob when IsEligible(rules.SelectedOpforPlatoon?.ID) => "RuMCMobDzhoAutomatonOPFOR",
            _ => fallback,
        };
    }

    public static void ApplySlots(Dictionary<ProtoId<JobPrototype>, int>? jobs, string? side, string? platoon)
    {
        if (jobs == null || !IsEligible(platoon) || string.IsNullOrEmpty(side))
            return;

        ProtoId<JobPrototype> job = side.Equals("opfor", StringComparison.OrdinalIgnoreCase) ? OpforJob : GovforJob;
        if (jobs.ContainsKey(job))
            jobs[job] = Slots;
    }

    private static bool IsEligible(string? platoon) => platoon is "BEAR" or "UPP";
}
