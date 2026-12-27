using Content.Shared.CMU14.Threats;
using Content.Shared.Corvax.CCCVars;
using Robust.Shared.Configuration;

namespace Content.Server.CMU14.Threats;

public sealed partial class ForceInterestSystem
{
    [Dependency] private IConfigurationManager _cfg = default!;

    /// <summary>Normal requirement, capped by <see cref="CCCVars.ForceInterestRequiredCap"/> when it is above zero.</summary>
    private int RuMCRequiredPlayers(int totalRoles)
    {
        var required = ForceInterest.RequiredPlayers(totalRoles);
        var cap = _cfg.GetCVar(CCCVars.ForceInterestRequiredCap);
        return cap > 0 ? Math.Min(required, cap) : required;
    }
}
