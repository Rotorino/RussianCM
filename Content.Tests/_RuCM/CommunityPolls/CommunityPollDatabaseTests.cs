using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using System;
using System.Linq;
using System.Net;
using Content.Server.Database;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using NUnit.Framework;

namespace Content.Tests._RuCM.CommunityPolls;

[TestFixture]
public sealed class CommunityPollDatabaseTests
{
    private static readonly DateTime Now = new(2026, 12, 25, 12, 0, 0, DateTimeKind.Utc);

    [Test]
    public void PlayerCanVoteInSuccessivePollsAndReadBackBothResults()
    {
        using var db = CreateDatabase();
        var player = AddPlayer(db);
        var past = AddPoll(db, Now.AddDays(-2), Now);
        var current = AddPoll(db, Now, Now.AddDays(1));
        Vote(db, past, player.UserId, 1);
        Vote(db, current, player.UserId, 2);
        db.SaveChanges();
        db.ChangeTracker.Clear();

        var polls = db.Set<CommunityPoll>();
        var active = polls.Single(p => p.CreatedAt <= Now && Now < p.EndsAt);
        var archived = polls.Include(p => p.Questions).ThenInclude(q => q.Options).Single(p => p.EndsAt <= Now);
        var votes = db.Set<CommunityPollSelection>().Where(v => v.UserId == player.UserId)
            .ToDictionary(v => v.PollId);
        Assert.Multiple(() =>
        {
            Assert.That(active.Id, Is.EqualTo(current.Id));
            Assert.That(archived.Id, Is.EqualTo(past.Id));
            Assert.That(archived.Questions[0].Options.Single(o => o.OptionId == votes[archived.Id].OptionId).Text, Is.EqualTo("Yes"));
            Assert.That(votes[active.Id].OptionId, Is.EqualTo(2));
            Assert.That(db.Set<CommunityPollVote>().Single(v => v.PollId == past.Id).VotedAt, Is.EqualTo(past.CreatedAt));
        });
    }

    [Test]
    public void DatabaseRejectsDuplicateVotesUnknownPlayersAndOptionsFromAnotherPoll()
    {
        using var db = CreateDatabase();
        var player = AddPlayer(db);
        var first = AddPoll(db, Now, Now.AddDays(1));
        var second = AddPoll(db, Now, Now.AddDays(2));
        first.Questions[0].Options.Add(new CommunityPollOption { QuestionId = 1, OptionId = 3, Text = "Other" });
        Vote(db, first, player.UserId, 1);
        db.SaveChanges();
        db.ChangeTracker.Clear();

        Vote(db, first, player.UserId, 2);
        AssertConstraintViolation(db);
        Vote(db, second, player.UserId, 3);
        AssertConstraintViolation(db);
        Vote(db, second, Guid.NewGuid(), 1);
        AssertConstraintViolation(db);
        Assert.That(db.Set<CommunityPollSelection>().Single().OptionId, Is.EqualTo(1));
    }

    [Test]
    public void PollCannotEndBeforeItOpens()
    {
        using var db = CreateDatabase();
        AddPoll(db, Now, Now.AddSeconds(-1));
        AssertConstraintViolation(db);
    }

    private static SqliteServerDbContext CreateDatabase()
    {
        var db = new SqliteServerDbContext(new DbContextOptionsBuilder<SqliteServerDbContext>()
            .UseSqlite("Data Source=:memory:;Foreign Keys=True").Options);
        db.Database.OpenConnection();
        db.Database.Migrate();
        return db;
    }

    private static Player AddPlayer(ServerDbContext db)
    {
        var player = new Player
        {
            UserId = Guid.NewGuid(),
            FirstSeenTime = Now.AddDays(-5),
            LastSeenTime = Now,
            LastSeenAddress = IPAddress.Loopback,
            LastSeenUserName = "Voter",
        };
        db.Add(player);
        return player;
    }

    private static CommunityPoll AddPoll(ServerDbContext db, DateTime start, DateTime end)
    {
        var poll = new CommunityPoll
        {
            Title = "Enable this mode?",
            CreatedAt = start,
            EndsAt = end,
            Questions =
            [
                new CommunityPollQuestion
                {
                    QuestionId = 1,
                    Prompt = "Enable this mode?",
                    Options =
                    [
                        new CommunityPollOption { OptionId = 1, Text = "Yes" },
                        new CommunityPollOption { OptionId = 2, Text = "No" },
                    ],
                },
            ],
        };
        db.Add(poll);
        return poll;
    }

    private static void Vote(ServerDbContext db, CommunityPoll poll, Guid userId, int optionId)
    {
        db.Add(new CommunityPollVote { PollId = poll.Id, UserId = userId, VotedAt = poll.CreatedAt });
        db.Add(new CommunityPollSelection { PollId = poll.Id, QuestionId = 1, OptionId = optionId, UserId = userId });
    }

    [Test]
    public void UpgradePreservesExistingSingleChoiceVotes()
    {
        using var db = new SqliteServerDbContext(new DbContextOptionsBuilder<SqliteServerDbContext>()
            .UseSqlite("Data Source=:memory:;Foreign Keys=True").Options);
        db.Database.OpenConnection();
        db.GetService<IMigrator>().Migrate("20261225234853_RuMCCommunityPolls");
        var user = AddPlayer(db).UserId;
        db.SaveChanges();
        var id = Guid.NewGuid();
        db.Database.ExecuteSqlInterpolated($"""
            INSERT INTO rumc_community_poll VALUES ({id}, 'Old', {Now}, {Now.AddDays(1)});
            INSERT INTO rumc_community_poll_option VALUES ({id}, 1, 'Yes'), ({id}, 2, 'No');
            INSERT INTO rumc_community_poll_vote VALUES ({id}, {user}, 2, {Now});
            """);
        db.Database.Migrate();
        Assert.That(db.Set<CommunityPollQuestion>().Single().Prompt, Is.EqualTo("Old"));
        Assert.That(db.Set<CommunityPollQuestion>().Single().IsRequired, Is.True);
        Assert.That(db.Set<CommunityPollVote>().Single().UserId, Is.EqualTo(user));
        Assert.That(db.Set<CommunityPollSelection>().Single().OptionId, Is.EqualTo(2));
    }

    [Test]
    public void PrivacyUpgradeKeepsTextAndAssignsIndependentKeys()
    {
        using var db = new SqliteServerDbContext(new DbContextOptionsBuilder<SqliteServerDbContext>()
            .UseSqlite("Data Source=:memory:;Foreign Keys=True").Options);
        db.Database.OpenConnection();
        db.GetService<IMigrator>().Migrate("20261226012135_RuMCPollQuestionRequired");
        var user = AddPlayer(db).UserId;
        db.SaveChanges();
        var id = Guid.NewGuid();
        db.Database.ExecuteSqlInterpolated($"""
            INSERT INTO rumc_community_poll VALUES ({id}, 'Old', {Now}, {Now.AddDays(1)});
            INSERT INTO rumc_poll_question (poll_id,question_id,prompt,kind) VALUES ({id},1,'A',2), ({id},2,'B',3);
            INSERT INTO rumc_poll_ballot (poll_id,user_id,voted_at) VALUES ({id},{user},{Now});
            INSERT INTO rumc_poll_text (poll_id,user_id,question_id,text)
                VALUES ({id},{user},1,'one'), ({id},{user},2,'two');
            """);
        db.Database.Migrate();
        var texts = db.Set<CommunityPollText>().OrderBy(t => t.QuestionId).ToArray();
        Assert.That(texts.Select(t => t.Text), Is.EqualTo(new[] { "one", "two" }));
        Assert.That(texts.Select(t => t.SortKey), Is.Unique);
        Assert.That(texts.Any(t => t.SortKey == Guid.Empty), Is.False);
    }

    private static void AssertConstraintViolation(ServerDbContext db)
    {
        var error = Assert.Throws<DbUpdateException>(() => db.SaveChanges());
        Assert.That(error!.InnerException, Is.TypeOf<SqliteException>()
            .With.Property(nameof(SqliteException.SqliteErrorCode)).EqualTo(19));
        db.ChangeTracker.Clear();
    }
}
