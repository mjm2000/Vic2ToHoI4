#ifndef OUT_HISTORY_DIGEST_H
#define OUT_HISTORY_DIGEST_H



#include "src/Configuration.h"
#include "src/HOI4World/HoI4World.h"
#include "src/Mappers/Provinces/ProvinceMapper.h"
#include "src/V2World/World/World.h"



// scripts/history.py reads wars and commanders from the save itself. This tells it what became of the countries and
// provinces in there.
void outputHistoryDigest(const Vic2::World& sourceWorld,
	 const HoI4::World& destWorld,
	 const Mappers::ProvinceMapper& provinceMapper,
	 const Configuration& theConfiguration);



#endif // OUT_HISTORY_DIGEST_H
