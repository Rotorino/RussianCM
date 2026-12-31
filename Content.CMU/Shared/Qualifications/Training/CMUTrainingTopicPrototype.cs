using Content.Shared._RMC14.Marines.Skills;
using Robust.Shared.Prototypes;
namespace Content.Shared.CMU14.Qualifications.Training;
/// <summary>A supervised drill or a practical lesson linked to a professional checklist.</summary>
[Prototype("cmuTrainingTopic")]
public sealed partial class CMUTrainingTopicPrototype : IPrototype
{
    [IdDataField] public string ID { get; private set; } = default!;
    [DataField(required: true)] public string Name { get; private set; } = "";
    [DataField] public bool BasicPractice { get; private set; }
    [DataField] public string Qualification { get; private set; } = "";
    [DataField] public string Item { get; private set; } = "";
    [DataField] public Dictionary<EntProtoId<SkillDefinitionComponent>, int> TemporarySkills { get; private set; } = new();
}
