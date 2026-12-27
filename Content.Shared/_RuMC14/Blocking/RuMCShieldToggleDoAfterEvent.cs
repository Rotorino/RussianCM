using System;
using Content.Shared.DoAfter;
using Robust.Shared.Serialization;

namespace Content.Shared.Blocking;

[Serializable, NetSerializable]
public sealed partial class RuMCShieldToggleDoAfterEvent : SimpleDoAfterEvent
{
    public bool Raise;
}
