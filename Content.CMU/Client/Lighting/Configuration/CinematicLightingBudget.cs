namespace Content.Client.CMU14.Lighting.Configuration;

/// <summary>Use consecutive real frames. Never change the user's preset or resize GPU buffers in combat.</summary>
internal struct CinematicLightingBudget
{
    private float _pressure;
    private float _recovery;
    public bool Reduced { get; private set; }

    public void Update(bool enabled, float frameSeconds, int sources, int flashes, int projections = 0)
    {
        if (!enabled)
        {
            this = default;
            return;
        }
        if (!float.IsFinite(frameSeconds) || frameSeconds <= 0f || frameSeconds > 0.25f)
            return;

        if (!Reduced)
        {
            if (frameSeconds > 0.022f && (flashes >= 3 || sources >= 16 || projections >= 128))
                _pressure += Math.Min(0.05f, frameSeconds);
            else
                _pressure = Math.Max(0, _pressure - 2 * frameSeconds);
            if (_pressure >= 0.24f)
                Reduced = true;
            return;
        }

        _recovery = frameSeconds < 0.0185f || flashes == 0 && sources < 12 && projections < 96
            ? _recovery + frameSeconds : 0f;
        if (_recovery >= 2f)
            this = default;
    }
}
