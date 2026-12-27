using Content.Shared.DoAfter;
using Robust.Shared.Serialization;

namespace Content.Shared.CMU14.Embassies;

[Serializable, NetSerializable]
public sealed partial class CMUCompareCopiesEvent : SimpleDoAfterEvent;
