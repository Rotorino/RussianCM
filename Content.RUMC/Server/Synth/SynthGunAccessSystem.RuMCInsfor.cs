using Content.Shared.Mind;
using Content.Shared.Roles;
using Content.Shared.Roles.Components;
using Robust.Shared.Prototypes;

namespace Content.Server.CMU14.Round.Antags;

public sealed partial class SynthGunAccessSystem
{
    /// <summary>
    /// INSFOR recruitment roles: subversion key and tattoo gun.
    /// </summary>
    private static readonly HashSet<ProtoId<AntagPrototype>> InsforRecruitRoles = new()
    {
        "CLFSubvertedSynthRole",
        "CLFRecruitRole",
    };

    /// <summary>
    /// Whether the mind holds an antagonist role other than INSFOR recruitment.
    /// </summary>
    private bool HasGunAntagRole(EntityUid mindId)
    {
        if (!TryComp(mindId, out MindComponent? mind))
            return false;

        foreach (var role in mind.MindRoleContainer.ContainedEntities)
        {
            if (!TryComp(role, out MindRoleComponent? roleComp) || !roleComp.Antag)
                continue;

            if (roleComp.AntagPrototype is not { } antag || !InsforRecruitRoles.Contains(antag))
                return true;
        }

        return false;
    }
}
