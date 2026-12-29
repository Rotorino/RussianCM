using System.Linq;
using System.Threading;
using Content.Shared._RuCM.Qualifications;
using Content.Shared.CMU14.Qualifications.Training;

namespace Content.Server._RuCM.Qualifications;

public sealed partial class QualificationService
{
    public bool CMUCanTeach(QualificationAuthority instructor, CMUTrainingTopicPrototype topic)
    {
        if (!instructor.CurrentParticipant)
            return false;

        var cache = Volatile.Read(ref _cache);
        var rank = GetInstructorRank(instructor, cache);
        if (topic.BasicPractice)
            return rank != null && topic.Qualification.Length == 0 && topic.Item.Length == 0;

        return cache.Definitions.TryGetValue(topic.Qualification, out var definition) && definition.Enabled
            && definition.Items.Any(step => step.Id == topic.Item && step.Enabled)
            && QualificationRules.CanTrain(rank, topic.Qualification);
    }
}
