using Content.Server.CMU14.Round;
using Content.Shared.Roles;
using Robust.Shared.Prototypes;

namespace Content.Server._RuMC14.WorkingJoe;

public static class RuMCDzhoAssignment
{
    private const string GovforJob = "AU14JobGOVFORWorkingJoe";
    private const string OpforJob = "AU14JobOPFORWorkingJoe";
    private const int Slots = 3;

    public static EntProtoId ResolveBody(PlatoonSpawnRuleSystem rules, string? preset, string? job, EntProtoId fallback)
    {
        return job switch
        {
            GovforJob when IsEligible(preset, rules.SelectedGovforPlatoon?.ID) => "RuMCMobDzhoAutomaton",
            OpforJob when IsEligible(preset, rules.SelectedOpforPlatoon?.ID) => "RuMCMobDzhoAutomatonOPFOR",
            _ => fallback,
        };
    }

    public static void ApplySlots(Dictionary<ProtoId<JobPrototype>, int>? jobs, string? preset, string? side, string? platoon)
    {
        if (jobs == null || !IsEligible(preset, platoon) || string.IsNullOrEmpty(side))
            return;

        ProtoId<JobPrototype> job;
        if (side.Equals("opfor", StringComparison.OrdinalIgnoreCase))
            job = OpforJob;
        else if (side.Equals("govfor", StringComparison.OrdinalIgnoreCase))
            job = GovforJob;
        else
            return;

        // A disabled slot must stay disabled even after the platoon has been selected.
        if (jobs.TryGetValue(job, out var current) && current > 0)
            jobs[job] = Slots;
    }

    private static bool IsEligible(string? preset, string? platoon) =>
        string.Equals(preset, "ForceOnForce", StringComparison.OrdinalIgnoreCase) && platoon is "BEAR" or "UPP";
}
