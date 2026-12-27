using System;
using System.Collections.Generic;
using System.Numerics;

namespace Content.Shared.CMU14.Expeditions;

/// <summary>Ranks short firing steps after the world has checked terrain, allies, and observed danger.</summary>
public static class CMUCombatMovementPolicy
{
    public static bool ShouldStrafe(bool underFire, bool usefulCover, bool committed, bool braced,
        double contactAge, double shotAge) => !usefulCover && !committed && !braced &&
        contactAge >= (underFire ? 0.15 : 0.3) && shotAge is >= 0 and <= 1.5;

    public static double SettleSeconds(bool underFire, bool closing) => closing || underFire ? 0.15 : 0.35;

    public static int SelectStep(IReadOnlyList<CMUCombatStepOption> options, Vector2 forward,
        float range, float preferredRange, float minimumRange, float maximumRange, float exposure, float crowding)
    {
        var best = -1;
        var bestScore = 0f;
        var side = new Vector2(-forward.Y, forward.X);
        for (var index = 0; index < options.Count; index++)
        {
            var option = options[index];
            var length = option.Offset.Length();
            var lateral = Math.Abs(Vector2.Dot(option.Offset, side));
            var closing = range > preferredRange + 1 && option.Range < range - 0.4f;
            if (!option.Safe || length is < 0.9f or > 1.75f || option.Range < minimumRange ||
                option.Range > maximumRange || option.Exposure > exposure + 0.25f || option.Crowding > crowding + 1 ||
                // A narrow corridor may only permit closing or backing out.
                lateral < 0.65f && !closing && (range >= preferredRange || option.Range < range + 0.4f))
                continue;
            var rangeGain = Math.Abs(range - preferredRange) - Math.Abs(option.Range - preferredRange);
            var score = (exposure - option.Exposure) * 3 + (crowding - option.Crowding) * 1.25f +
                rangeGain * (closing ? 1.25f : 0.8f) + lateral * 0.8f - length * 0.12f;
            if (score <= bestScore)
                continue;
            best = index;
            bestScore = score;
        }
        return best;
    }
}

public readonly record struct CMUCombatStepOption(Vector2 Offset, float Range, float Exposure, float Crowding, bool Safe);
