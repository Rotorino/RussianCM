using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Content.Server.Database;

[Table("rumc_community_poll")]
public sealed class CommunityPoll
{
    [Column("id")]
    public Guid Id { get; set; }
    public Guid? CreatorId { get; set; }
    public Guid? OperationId { get; set; }
    [Column("question")]
    public required string Title { get; set; }
    public required DateTime CreatedAt { get; set; }
    public required DateTime EndsAt { get; set; }
    public List<CommunityPollQuestion> Questions { get; set; } = [];
}

[Table("rumc_poll_question")]
public sealed class CommunityPollQuestion
{
    public Guid PollId { get; set; }
    public int QuestionId { get; set; }
    public required string Prompt { get; set; }
    public int Kind { get; set; }
    public bool IsRequired { get; set; } = true;
    public List<CommunityPollOption> Options { get; set; } = [];
}

[Table("rumc_poll_option")]
public sealed class CommunityPollOption
{
    public Guid PollId { get; set; }
    public int QuestionId { get; set; }
    public int OptionId { get; set; }
    public required string Text { get; set; }
}

/// <summary>One ballot per account, regardless of the number of questions and selections.</summary>
[Table("rumc_poll_ballot")]
public sealed class CommunityPollVote
{
    public Guid PollId { get; set; }
    public Guid UserId { get; set; }
    public required DateTime VotedAt { get; set; }
}

[Table("rumc_poll_selection")]
public sealed class CommunityPollSelection
{
    public Guid PollId { get; set; }
    public Guid UserId { get; set; }
    public int QuestionId { get; set; }
    public int OptionId { get; set; }
}

[Table("rumc_poll_text")]
public sealed class CommunityPollText
{
    // Independent per answer, including different questions on the same ballot.
    public Guid SortKey { get; set; } = Guid.NewGuid();
    public Guid PollId { get; set; }
    public Guid UserId { get; set; }
    public int QuestionId { get; set; }
    public required string Text { get; set; }
}

internal static class CommunityPollModel
{
    public static void Configure(ModelBuilder modelBuilder)
    {
        var poll = modelBuilder.Entity<CommunityPoll>();
        poll.HasIndex(p => p.EndsAt);
        poll.HasIndex(p => new { p.CreatorId, p.OperationId }).IsUnique().HasDatabaseName("IX_poll_publication");
        poll.ToTable(table => table.HasCheckConstraint("CommunityPollTimes", "ends_at > created_at"));

        var question = modelBuilder.Entity<CommunityPollQuestion>();
        question.Property(q => q.IsRequired).HasDefaultValue(true);
        question.HasKey(q => new { q.PollId, q.QuestionId });
        question.HasOne<CommunityPoll>().WithMany(p => p.Questions).HasForeignKey(q => q.PollId);

        var option = modelBuilder.Entity<CommunityPollOption>();
        option.HasKey(o => new { o.PollId, o.QuestionId, o.OptionId });
        option.HasOne<CommunityPollQuestion>().WithMany(q => q.Options)
            .HasForeignKey(o => new { o.PollId, o.QuestionId });

        var vote = modelBuilder.Entity<CommunityPollVote>();
        vote.HasKey(v => new { v.PollId, v.UserId });
        vote.HasOne<CommunityPoll>().WithMany().HasForeignKey(v => v.PollId);
        vote.HasOne<Player>().WithMany().HasForeignKey(v => v.UserId)
            .HasPrincipalKey(p => p.UserId).OnDelete(DeleteBehavior.Cascade);

        var selection = modelBuilder.Entity<CommunityPollSelection>();
        selection.HasKey(s => new { s.PollId, s.UserId, s.QuestionId, s.OptionId });
        selection.HasOne<CommunityPollVote>().WithMany().HasForeignKey(s => new { s.PollId, s.UserId });
        selection.HasOne<CommunityPollOption>().WithMany()
            .HasForeignKey(s => new { s.PollId, s.QuestionId, s.OptionId });

        var text = modelBuilder.Entity<CommunityPollText>();
        text.HasIndex(t => new { t.PollId, t.QuestionId });
        text.HasIndex(t => new { t.PollId, t.QuestionId, t.SortKey }).HasDatabaseName("IX_poll_text_order");
        text.HasKey(t => new { t.PollId, t.UserId, t.QuestionId });
        text.HasOne<CommunityPollVote>().WithMany().HasForeignKey(t => new { t.PollId, t.UserId });
        text.HasOne<CommunityPollQuestion>().WithMany().HasForeignKey(t => new { t.PollId, t.QuestionId });
    }
}
