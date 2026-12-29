using Content.Shared._RMC14.Marines.Roles.Ranks;
using Robust.Shared.Prototypes;

namespace Content.Shared.Roles;

public sealed partial class JobPrototype
{
    /// <summary>Fixed insignia for the GOVFOR training staff in Insurgency.</summary>
    [DataField]
    public CMUInstructorGrade? InstructorGrade { get; private set; }
}

[DataDefinition]
public sealed partial class CMUInstructorGrade
{
    [DataField(required: true)] public ProtoId<RankPrototype> Rank;
    [DataField(required: true)] public EntProtoId Chevron;
    [DataField(required: true)] public LocId Prefix;
}
