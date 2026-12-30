#include "src/Mappers/Provinces/VersionedMappingsFactory.h"
#include "external/common_items/CommonRegexes.h"
#include "external/common_items/ParserHelpers.h"
#include <algorithm>



namespace
{

// A province can be in more than one link. All of them count.
void addMissing(std::vector<int>& provinces, const std::vector<int>& additions)
{
	for (const auto addition: additions)
	{
		if (std::ranges::find(provinces, addition) == provinces.end())
		{
			provinces.push_back(addition);
		}
	}
}

} // namespace



Mappers::VersionedMappings::Factory::Factory()
{
	registerKeyword("link", [this](std::istream& theStream) {
		const auto theMapping = provinceMappingFactory.importProvinceMapping(theStream);
		if (theMapping->getHoI4Provinces().empty() && theMapping->getVic2Provinces().empty())
		{
			return;
		}
		insertIntoHoI4ToVic2ProvinceMap(theMapping->getVic2Provinces(), theMapping->getHoI4Provinces());
		insertIntoVic2ToHoI4ProvinceMap(theMapping->getVic2Provinces(), theMapping->getHoI4Provinces());
	});
	registerRegex(commonItems::catchallRegex, commonItems::ignoreItem);
}


std::unique_ptr<Mappers::VersionedMappings> Mappers::VersionedMappings::Factory::importVersionedMappings(
	 std::istream& theStream)
{
	versionedMappings = std::make_unique<VersionedMappings>();
	parseStream(theStream);
	return std::move(versionedMappings);
}


void Mappers::VersionedMappings::Factory::insertIntoHoI4ToVic2ProvinceMap(const std::vector<int>& Vic2Provinces,
	 const std::vector<int>& HoI4Provinces)
{
	for (auto num: HoI4Provinces)
	{
		addMissing(versionedMappings->HoI4ToVic2ProvinceMap[num], Vic2Provinces);
	}
}


void Mappers::VersionedMappings::Factory::insertIntoVic2ToHoI4ProvinceMap(const std::vector<int>& Vic2Provinces,
	 const std::vector<int>& HoI4Provinces)
{
	for (auto num: Vic2Provinces)
	{
		addMissing(versionedMappings->Vic2ToHoI4ProvinceMap[num], HoI4Provinces);
	}
}