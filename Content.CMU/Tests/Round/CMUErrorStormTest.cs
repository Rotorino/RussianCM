using System;
using System.Collections.Generic;
using Content.Server.CMU14.HelpRelay.ErrorRelay;
using Content.Server.CMU14.HelpRelay.Systems;
using NUnit.Framework;

namespace Content.CMU.Tests.Round;

public sealed class CMUErrorStormTest
{
    [Test]
    public void AlternatingResolveAndRuntimeErrorsFitOnePost()
    {
        var lines = new List<ErrorLine>();
        for (var i = 0; i < 128; i++)
        {
            lines.Add(new ErrorLine { Sawmill = "resolve", Level = "Error", Text = "Missing records" });
            lines.Add(new ErrorLine { Sawmill = "runtime", Level = "Error", Text = "Manifest exception" });
        }

        ErrorRelayFormat.GroupRepeated(lines);
        var message = ErrorRelayFormat.BuildDescription(lines, 2800, out var overflow);
        Assert.That(overflow, Is.Zero);
        Assert.That(message, Does.Contain("Missing records\n_×128_"));
        Assert.That(message, Does.Contain("Manifest exception\n_×128_"));
    }

    [TestCase(null, "{\"retry_after\":0.422}", 1.2)]
    [TestCase(null, "{\"retry_after\":3.5}", 3.5)]
    [TestCase(5, "{}", 5)]
    [TestCase(null, "invalid", 15)]
    public void RateLimitRespectsCooldownAndMinimumSpacing(double? header, string body, double expected)
    {
        var delay = HelpRelayManager.RateLimitDelay(header.HasValue ? TimeSpan.FromSeconds(header.Value) : null, body);
        Assert.That(delay.TotalSeconds, Is.EqualTo(expected));
    }
}
