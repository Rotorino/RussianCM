using Content.Shared.Actions;
using Content.Shared.Eui;
using Robust.Shared.Serialization;

namespace Content.Shared._RuMC14.Squads;

public sealed partial class RuMCFieldCommandActionEvent : InstantActionEvent;

[Serializable, NetSerializable]
public sealed record RuMCFieldMember(NetEntity Id, string Name, string Squad, string? Team, bool Leader, string[] Teams);

[Serializable, NetSerializable]
public sealed class RuMCFieldCommandState : EuiStateBase
{
    public bool Cell;
    public string[] CellTeams = [];
    public List<RuMCFieldMember> Members = new();
    public string Feedback = string.Empty;
}

[Serializable, NetSerializable]
public enum RuMCFieldOperation : byte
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
public sealed class RuMCFieldCommandMessage(RuMCFieldOperation operation, string text = "", NetEntity member = default)
    : EuiMessageBase
{
    public RuMCFieldOperation Operation { get; } = operation;
    public string Text { get; } = text;
    public NetEntity Member { get; } = member;
}
