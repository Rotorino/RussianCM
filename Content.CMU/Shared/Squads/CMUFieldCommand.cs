using Content.Shared.Actions;
using Content.Shared.Eui;
using Robust.Shared.Serialization;

namespace Content.Shared.CMU14.Squads;

public sealed partial class CMUFieldCommandActionEvent : InstantActionEvent;

[Serializable, NetSerializable]
public sealed record CMUFieldMember(NetEntity Id, string Name, string Squad, string? Team, bool Leader, string[] Teams);

[Serializable, NetSerializable]
public sealed class CMUFieldCommandState : EuiStateBase
{
    public bool Cell;
    public string[] CellTeams = [];
    public List<CMUFieldMember> Members = new();
    public string Feedback = string.Empty;
}

[Serializable, NetSerializable]
public enum CMUFieldOperation : byte
{
    Refresh,
    Announce,
    Create,
    Disband,
    Assign,
    Promote,
    Demote,
}

[Serializable, NetSerializable]
public sealed class CMUFieldCommandMessage(CMUFieldOperation operation, string text = "", NetEntity member = default)
    : EuiMessageBase
{
    public CMUFieldOperation Operation { get; } = operation;
    public string Text { get; } = text;
    public NetEntity Member { get; } = member;
}
