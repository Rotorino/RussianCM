using System.Linq;
using Robust.Shared.Serialization;

namespace Content.Shared._RuCM.CommunityPolls;

// Stored in the database. Keep numeric values stable.
[Serializable, NetSerializable]
public enum PollQuestionKind : byte
{
    Single = 0,
    Multiple = 1,
    ShortText = 2,
    LongText = 3,
}

[Serializable, NetSerializable]
public sealed record PollQuestionDraft(string Prompt, PollQuestionKind Kind, string[] Options, bool IsRequired = true);

/// <summary>One response per question in the order sent by the server.</summary>
[Serializable, NetSerializable]
public sealed record PollResponse(int[] Options, string Text);

public static class CommunityPollRules
{
    public const int TitleLength = 100;
    public const int PromptLength = 400;
    public const int OptionLength = 160;
    public const int MaxQuestions = 12;
    public const int MaxOptions = 12;
    public const int MaxMinutes = 365 * 24 * 60;
    public const int MaxActive = 10;
    public const int ArchivePageSize = 10;
    public const int TextPageSize = 10;

    public static int TextLimit(this PollQuestionKind kind) => kind switch
    {
        PollQuestionKind.ShortText => 200,
        PollQuestionKind.LongText => 2000,
        _ => 0,
    };

    private static bool ValidLine(string value, int max)
        => !string.IsNullOrWhiteSpace(value) && value.Length <= max && !value.Any(char.IsControl);

    public static bool ValidDraft(string title, PollQuestionDraft[] questions)
    {
        if (!ValidLine(title, TitleLength) || questions is not { Length: > 0 and <= MaxQuestions })
            return false;

        foreach (var question in questions)
        {
            if (question?.Options == null || !ValidLine(question.Prompt, PromptLength))
                return false;

            var options = question.Options;
            if (question.Kind.TextLimit() > 0)
            {
                if (options.Length != 0)
                    return false;
                continue;
            }

            if (question.Kind is not (PollQuestionKind.Single or PollQuestionKind.Multiple)
                || options.Length is < 2 or > MaxOptions
                || options.Any(o => !ValidLine(o, OptionLength))
                || options.Select(o => o.Trim()).Distinct(StringComparer.OrdinalIgnoreCase).Count() != options.Length)
                return false;
        }
        return true;
    }

    public static bool HasAnswer(PollResponse answer)
        => answer.Options.Length != 0 || !string.IsNullOrWhiteSpace(answer.Text);

    public static bool ValidResponse(PollQuestionKind kind, int optionCount, bool isRequired, PollResponse answer)
    {
        if (answer?.Options == null || answer.Text == null)
            return false;

        var choices = answer.Options;
        if (kind.TextLimit() is > 0 and var max)
            return choices.Length == 0 && answer.Text.Length <= max
                && (!isRequired || !string.IsNullOrWhiteSpace(answer.Text))
                && !answer.Text.Any(c => char.IsControl(c) &&
                    !(kind == PollQuestionKind.LongText && c is '\n' or '\r' or '\t'));

        if (choices.Length == 0)
            return !isRequired && answer.Text.Length == 0 && kind is PollQuestionKind.Single or PollQuestionKind.Multiple;

        return answer.Text.Length == 0 && choices.Length <= optionCount
            && (kind == PollQuestionKind.Multiple || kind == PollQuestionKind.Single && choices.Length == 1)
            && choices.All(i => i >= 1 && i <= optionCount)
            && choices.Distinct().Count() == choices.Length;
    }
}

[Serializable, NetSerializable]
public sealed record CommunityPollAnswer(int Id, string Text, int Votes, bool Selected);

[Serializable, NetSerializable]
public sealed record PollQuestionEntry(int Id, string Prompt, PollQuestionKind Kind,
    CommunityPollAnswer[] Options, string? OwnText, bool IsRequired, int Respondents);

/// <summary>Times are UTC ticks. Other players' text never appears in this payload.</summary>
[Serializable, NetSerializable]
public sealed record CommunityPollEntry(Guid Id, string Title, long CreatedAt, long EndsAt,
    int TotalVotes, bool Answered, PollQuestionEntry[] Questions);

[Serializable, NetSerializable]
public sealed record PollCard(Guid Id, string Title, long CreatedAt, long EndsAt, int TotalVotes, bool Answered);

[Serializable, NetSerializable]
public enum CommunityPollStatus : byte
{
    Ok,
    Closed,
    InvalidChoice,
    Unavailable,
    Busy,
    Full,
    Unchanged,
}

public enum PollAction : byte
{
    Badge,
    List,
    Detail,
    Vote,
    AdminList,
    AdminDetail,
    Create,
    Close,
    ReadText,
}

[Serializable, NetSerializable]
public sealed class PollReply
{
    public Guid RequestId { get; set; }
    public long ServerTime { get; set; }
    public CommunityPollStatus Status { get; set; }
    public PollCard[] Cards { get; set; } = [];
    public CommunityPollEntry? Detail { get; set; }
    public string[] Texts { get; set; } = [];
    public Guid PollId { get; set; }
    public int Unanswered { get; set; }
    public long NextExpiry { get; set; }
    public bool More { get; set; }
}

// The only broadcast. Never put poll content or identifying information here.
[Serializable, NetSerializable]
public sealed class CommunityPollChangedEvent : EntityEventArgs;
