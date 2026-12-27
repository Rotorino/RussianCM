using Robust.Shared.Input;

namespace Content.Shared._RuMC14.Input;

[KeyFunctions]
public sealed class RuMCKeyFunctions
{
    public static readonly BoundKeyFunction RuMCLookLevelUp = "RuMCLookLevelUp";
    public static readonly BoundKeyFunction RuMCLookLevelDown = "RuMCLookLevelDown";

    /// <summary>
    /// Held while scrolling the wheel to change the look-up level.
    /// </summary>
    public static readonly BoundKeyFunction RuMCLookLevelWheel = "RuMCLookLevelWheel";
}
