#include "external/common_items/external/googletest/googletest/include/gtest/gtest.h"
#include "src/HOI4World/FocusTrees/HistoryBranches.h"
#include <sstream>



namespace
{

HoI4::HistoryBranch MakeBranch(const std::string& rules)
{
	std::stringstream input("= {\n name = test\n" + rules + "\n focus = {\n id = test_1\n }\n}\n");
	return HoI4::HistoryBranch(input);
}

} // namespace



TEST(HoI4World_FocusTrees_HistoryBranches, FlagTagOrGovernmentIsEnough)
{
	const auto branch = MakeBranch("flag = a\n tag = CSA\n government = democracy");

	EXPECT_TRUE(branch.matches("USA", "x", {"a"}));
	EXPECT_TRUE(branch.matches("CSA", "x", {}));
	EXPECT_TRUE(branch.matches("USA", "democracy", {}));
	EXPECT_FALSE(branch.matches("USA", "x", {"b"}));
}


TEST(HoI4World_FocusTrees_HistoryBranches, JoinedFlagsAreAllNeeded)
{
	const auto branch = MakeBranch("flag = a+b");

	EXPECT_FALSE(branch.matches("USA", "x", {"a"}));
	EXPECT_TRUE(branch.matches("USA", "x", {"a", "b"}));
}


TEST(HoI4World_FocusTrees_HistoryBranches, NumberOfMatchesCanBeSet)
{
	const auto branch = MakeBranch("needs = 2\n flag = a\n flag = b\n flag = c");

	EXPECT_FALSE(branch.matches("USA", "x", {"a"}));
	EXPECT_TRUE(branch.matches("USA", "x", {"a", "c"}));
}


TEST(HoI4World_FocusTrees_HistoryBranches, ExcludedFlagPreventsMatch)
{
	const auto branch = MakeBranch("flag = a\n not = b");

	EXPECT_TRUE(branch.matches("USA", "x", {"a"}));
	EXPECT_FALSE(branch.matches("USA", "x", {"a", "b"}));
}


TEST(HoI4World_FocusTrees_HistoryBranches, BestBranchesComeFirstUpToTheMaximum)
{
	const HoI4::HistoryBranches branches("Configurables/test_history_focuses.txt");

	const auto two = branches.getBranches("USA", "x", {"a", "b", "c"}, 2);

	ASSERT_EQ(2, two.size());
	EXPECT_EQ("high", two[0].getName());
	EXPECT_EQ("middle", two[1].getName());
}
