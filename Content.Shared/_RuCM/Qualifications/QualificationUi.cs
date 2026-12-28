using System;
using System.Collections.Generic;
using Content.Shared.Eui;
using Robust.Shared.Serialization;

namespace Content.Shared._RuCM.Qualifications;

[Serializable, NetSerializable]
public enum QualificationAction
{
    View, Complete, Certify, Note, Suspend, ConfirmSuspension, Restore, Revoke, Grant,
    SaveRole, SaveDefinition, SaveInstructor, SaveManagement, SaveCommandJobs, CorrectProgress,
    MigrationPreview, MigrationExecute, SaveMigrationSettings, ResetRecruit,
    TrainingAssign, TrainingRelease, TrainingStart, TrainingFinish, TrainingTrack // CMU14
}

[Serializable, NetSerializable]
public sealed class QualificationEuiState : EuiStateBase
{
    public QualificationView View { get; }
    public QualificationEuiState(QualificationView view) { View = view; }
}

[Serializable, NetSerializable]
public sealed class QualificationEuiRequest : EuiMessageBase
{
    public QualificationAction Action { get; }
    public QualificationRequest Request { get; }
    public QualificationEuiRequest(QualificationAction action, QualificationRequest request) { Action = action; Request = request; }
}

[Serializable, NetSerializable]
public enum QualificationUiKey { Main }

[Serializable, NetSerializable]
public sealed class QualificationBoundRequest : BoundUserInterfaceMessage
{
    public QualificationAction Action { get; }
    public QualificationRequest Request { get; }
    public QualificationBoundRequest(QualificationAction action, QualificationRequest request) { Action = action; Request = request; }
}

[Serializable, NetSerializable]
public sealed class QualificationBoundView : BoundUserInterfaceMessage
{
    public QualificationView View { get; }
    public QualificationBoundView(QualificationView view) { View = view; }
}

// Engine-serialized contracts. Only server persistence/API adapters use JSON.
[Serializable, NetSerializable]
public sealed class QualificationRequest
{
    public Guid RequestId { get; set; }
    public Guid Target { get; set; }
    public Guid Instructor { get; set; } // CMU14: explicit single-account reassignment.
    public string TargetName { get; set; } = "";
    public string Qualification { get; set; } = "";
    public string Item { get; set; } = "";
    public string Reason { get; set; } = "";
    public Guid Suspension { get; set; }
    public long Revision { get; set; }
    public string Payload { get; set; } = "";
    public string PreviewToken { get; set; } = "";
    public QualificationConfiguration? Configuration { get; set; }
}

[Serializable, NetSerializable]
public sealed class QualificationConfiguration
{
    public RoleRequirement? Role { get; set; }
    public QualificationDefinition? Definition { get; set; }
    public InstructorAccreditation? Instructor { get; set; }
    public HashSet<Guid>? Management { get; set; }
    public HashSet<string>? OfficerJobs { get; set; }
    public HashSet<string>? CommandingOfficerJobs { get; set; }
    public Dictionary<string, HashSet<string>>? MigrationGroups { get; set; }
    public Dictionary<string, string>? TrackerAliases { get; set; }
    public HashSet<Guid>? Roster { get; set; }
    public bool ScanAllHistorical { get; set; } // CMU14
}

[Serializable, NetSerializable]
public sealed class QualificationMigrationPreview
{
    public Dictionary<string, int> Counts { get; set; } = new();
    public int Records { get; set; }
    // CMU14: report full scan scope without transferring historical account lists.
    public int AccountsScanned { get; set; }
    public int PlayersReceiving { get; set; }
    public bool Completed { get; set; }
}

[Serializable, NetSerializable]
public sealed class QualificationView
{
    public Guid ResponseId { get; set; }
    public QualificationStore Store { get; set; } = new();
    public Guid Viewer { get; set; }
    public Guid Target { get; set; }
    public bool Management { get; set; }
    // CMU14 Training Begin: round-only roster, never part of QualificationStore.
    public bool TrainingInstructor { get; set; }
    public List<Content.Shared.CMU14.Qualifications.Training.CMUTrainingRosterEntry> TrainingRecruits { get; set; } = new();
    public List<Content.Shared.CMU14.Qualifications.Training.CMUTrainingTopicView> TrainingTopics { get; set; } = new();
    public Dictionary<Guid, string> TrainingInstructors { get; set; } = new();
    // CMU14 End
    public bool Instructor { get; set; }
    public bool InstructorOnDuty { get; set; }
    public bool InstructorInLobby { get; set; } // CMU14: persistent records only, never live lessons.
    public bool TargetManagement { get; set; } // CMU14: role requirements for this record, without exposing the ACL.
    public bool TargetRequiresAssignment { get; set; } // CMU14
    public bool TargetOnline { get; set; }
    public bool TargetSynthetic { get; set; }
    public bool Officer { get; set; }
    public bool CommandingOfficer { get; set; }
    public bool Administrator { get; set; }
    public bool Available { get; set; }
    public bool Enforcing { get; set; }
    public string Error { get; set; } = "";
    public string PreviewToken { get; set; } = "";
    public QualificationMigrationPreview? Preview { get; set; }
    public System.Collections.Generic.Dictionary<Guid, string> OnlinePlayers { get; set; } = new();
    public Dictionary<Guid, string> AccountNames { get; set; } = new();
    public System.Collections.Generic.Dictionary<string, string> Jobs { get; set; } = new();
    public System.Collections.Generic.Dictionary<string, double> Metrics { get; set; } = new();
}
