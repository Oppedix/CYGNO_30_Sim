//
// ********************************************************************
// * License and Disclaimer                                           *
// *                                                                  *
// * The  Geant4 software  is  copyright of the Copyright Holders  of *
// * the Geant4 Collaboration.  It is provided  under  the terms  and *
// * conditions of the Geant4 Software License,  included in the file *
// * LICENSE and available at  http://cern.ch/geant4/license .  These *
// * include a list of copyright holders.                             *
// *                                                                  *
// * Neither the authors of this software system, nor their employing *
// * institutes,nor the agencies providing financial support for this *
// * work  make  any representation or  warranty, express or implied, *
// * regarding  this  software system or assume any liability for its *
// * use.  Please see the license in the file  LICENSE  and URL above *
// * for the full disclaimer and the limitation of liability.         *
// *                                                                  *
// * This  code  implementation is the result of  the  scientific and *
// * technical work of the GEANT4 collaboration.                      *
// * By using,  copying,  modifying or  distributing the software (or *
// * any work based  on the software)  you  agree  to acknowledge its *
// * use  in  resulting  scientific  publications,  and indicate your *
// * acceptance of all terms of the Geant4 Software license.          *
// ********************************************************************
//
/// \file DetectorConstruction.hh
/// \brief Build CYGNO materials and repeated module geometry; attach gas sensitivity.
//
// 
//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo......
//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo...... 

#ifndef DetectorConstruction_h
#define DetectorConstruction_h 1

#include "G4VUserDetectorConstruction.hh"
#include "G4VPhysicalVolume.hh"
#include "G4PhysicalVolumeStore.hh"
#include "cygno/output/SensitiveDetector.hh"
#include "globals.hh"
#include "common/DetectorGeometry.hh"
#include <map>

class G4Material;
class G4LogicalVolume;


//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo......
class G4VPhysicalVolume;

class DetectorConstruction : public G4VUserDetectorConstruction
{
  public:
  
    explicit DetectorConstruction(cygno::geometry::LayoutId layout =
        cygno::geometry::LayoutId::Current5x5x3);
   ~DetectorConstruction();

    // Geant4 calls this during kernel initialization to build the full World.
    G4VPhysicalVolume* Construct() override;
                        
  G4double GetWorldSizeX() {return fWorldSize_x;};
  G4double GetWorldSizeY() {return fWorldSize_y;};
  G4double GetWorldSizeZ() {return fWorldSize_z;}; 

  // Singular pointers retain only the LAST placement in each construction loop.
  // Use the ordered name lists/store below when selecting among all sources.
  G4VPhysicalVolume* GetCathodesVolumes() {return fPhysicalCathodes;}
  G4VPhysicalVolume* GetRingsSupportPlus() {return fPhysicRingsSupportPlus;}
  G4VPhysicalVolume* GetRingsSupportMinus() {return fPhysicRingsSupportMinus;}
  G4VPhysicalVolume* GetResistorsPlus() {return fPhysicResistorsPlus;}
  G4VPhysicalVolume* GetResistorsMinus() {return fPhysicResistorsMinus;}
  G4VPhysicalVolume* GetRingStripsPlus() {return fPhysicRingStripsPlus;}
  G4VPhysicalVolume* GetRingStripsMinus() {return fPhysicRingStripsMinus;}
  G4VPhysicalVolume* GetVessel() {return fPhysicVessel;} 

  G4double GetRingsSupportWidth() {return fRingSupportWidth;}
  G4double GetRingStripsWidth() {return fRingStripWidth;}
  G4double GetResistorWidth() {return fResistorWidth;}
  G4double GetLensWidth() {return fLensWidth;}
  G4double GetSensorWidth() {return fSensorWidth;}
  G4double GetVesselWidth() {return fVesselWidth;}
  
  G4PhysicalVolumeStore* GetVolumeStored() {return fPhysVolStore;}

  std::vector<G4String> GetCathodeList() {return fListCathode;}
  std::vector<G4String> GetCathodesCopperList() {return fListCathodesCopper;}
  std::vector<G4String> GetCathodesPolyimideList() {return fListCathodesPolyimide;}
  std::vector<G4String> GetGEMsCopperList() {return fListGEMsCopper;}
  std::vector<G4String> GetGEMsPolyimideList() {return fListGEMsPolyimide;}
  std::vector<G4String> GetRingsSupportList() {return fListSupportRings;}
  std::vector<G4String> GetRingStripstList() {return fListRingStrips;}
  std::vector<G4String> GetResistorList() {return fListResistors;}
  std::vector<G4String> GetLensList() {return fListLens;}
  std::vector<G4String> GetSensorsList() {return fListSensors;}
  std::vector<G4String> GetGasList() {return fListDetector;}
  // v5 only: LensSilica, LensPMMA, LensPC, LensBarrel and Windows.
  const std::map<G4String,std::vector<G4String>>& GetOpticsLists() const {return fOpticsLists;}
  // Every non-empty material source; the optional gas source is GetGasList().
  std::map<G4String,std::vector<G4String>> GetSourceLists() const;
  // Material of this logical volume only (daughters excluded), analytic for lens parts and the v5 vessel.
  G4double GetSourceVolume(const G4LogicalVolume* logical) const;
  G4double GetSourceMass(G4LogicalVolume* logical) const;

  // G4LogicalVolume stores its sensitive detector separately for each worker.
  SensitiveDetector* GetSensitiveDetector();
  const std::map<G4String, G4double>& GetComponentMasses() const { return fMassMap; }
  const cygno::geometry::LayoutProfile& GetLayoutProfile() const { return fLayoutProfile; }
  
  private:
  struct Materials {
    G4Material *air, *copper, *glass, *pmma, *fusedSilica, *silicon, *gas, *polyimide;
    G4Material *lensSilica = nullptr, *polycarbonate = nullptr; // v5 only
  };
  Materials DefineMaterials();
  G4VPhysicalVolume* BuildWorld();
  void BuildCathodes();
  void BuildGEMs();
  void BuildFieldCage();
  void BuildVessel();
  void BuildShielding();
  void BuildWaterTank();
  void BuildOptics();
  void BuildOpticsVessel();
  void BuildLobreOptics();
  void PlaceAtCameras(G4LogicalVolume* logical, const G4String& name, G4double z,
                      std::vector<G4String>& placements, G4LogicalVolume* mother);
  void BuildSensitiveGasVolumes();
  G4VPhysicalVolume* PlaceInModule(const cygno::geometry::ModulePlacement& module,
      G4LogicalVolume* logical, const G4ThreeVector& localOffset,
      const G4String& namePrefix, G4int localCopy,
      std::vector<G4String>& sourceNames, G4LogicalVolume* mother = nullptr,
      G4RotationMatrix* rotation = nullptr);

  Materials fMaterials{};
  const cygno::geometry::LayoutProfile fLayoutProfile;
  std::vector<cygno::geometry::ModulePlacement> fModuleLayout;
  G4LogicalVolume* fWorldLogical = nullptr;
  G4LogicalVolume* fInteriorLogical = nullptr; // mother of cathodes, GEMs, cages and drift gas
  std::map<G4String, G4double> fMassMap;
  std::map<const G4LogicalVolume*, G4double> fExactVolumes;
  std::map<G4String, std::vector<G4String>> fOpticsLists;
  
  G4double fWorldSize_x;
  G4double fWorldSize_y;
  G4double fWorldSize_z;

  G4double fRingSupportWidth;
  G4double fRingStripWidth;
  G4double fResistorWidth;
  G4double fLensWidth;
  G4double fSensorWidth;
  G4double fVesselWidth;
  
  std::vector<G4String> fListCathode;
  std::vector<G4String> fListCathodesPolyimide;
  std::vector<G4String> fListCathodesCopper;
  std::vector<G4String> fListGEMsCopper;
  std::vector<G4String> fListGEMsPolyimide;
  std::vector<G4String> fListSupportRings;
  std::vector<G4String> fListRingStrips;
  std::vector<G4String> fListResistors;
  std::vector<G4String> fListLens;
  std::vector<G4String> fListSensors;
  std::vector<G4String> fListDetector;
  
  G4VPhysicalVolume* fPhysicalCathodes;
  G4VPhysicalVolume* fPhysicRingsSupportPlus;
  G4VPhysicalVolume* fPhysicRingsSupportMinus;
  G4VPhysicalVolume* fPhysicRingStripsPlus;
  G4VPhysicalVolume* fPhysicRingStripsMinus;
  G4VPhysicalVolume* fPhysicResistorsMinus;
  G4VPhysicalVolume* fPhysicResistorsPlus;
  G4VPhysicalVolume* fPhysicVessel;
  G4VPhysicalVolume* fPhysicLensPlus;
  G4VPhysicalVolume* fPhysicLensMinus;
  G4VPhysicalVolume* fPhysicSensorsPlus;
  G4VPhysicalVolume* fPhysicSensorsMinus;
  
  
  G4PhysicalVolumeStore* fPhysVolStore;

  G4LogicalVolume* fLogicalGasVolume;

  
  // Called for each worker after geometry construction; no field is installed.
  void ConstructSDandField() override;
  
};

//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo......

#endif
