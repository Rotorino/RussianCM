using Content.Shared.Roles;

namespace Content.Server.CMU14.Qualifications;

/// <summary>Instructor billets carry the same grade in every platoon, even without a uniform.</summary>
[RegisterComponent]
public sealed partial class CMUInstructorGradeComponent : Component
{
    public CMUInstructorGrade Grade = default!;
}
