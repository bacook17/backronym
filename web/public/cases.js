const cases = [
  {
    "target": "FRIDAY",
    "description": "A Python package fits parametric models to radio interferometric visibilities using automatic differentiation.",
    "locks": [
      "Radio Interferometric Data"
    ],
    "banned": [
      "Fast"
    ],
    "max_internal": 1,
    "astra": [
      "Fitting Radio Interferometric Data with Autodiff in Python",
      "Fitting Radio Interferometric Data by Automatic Differentiation in Python",
      "Fitting Radio Interferometric Data with Automatically Differentiated Models in Python",
      "Fitting Radio Interferometric Data with an Autodiff Python Package",
      "Fitting Visibility Models to Radio Interferometric Data with Autodiff in Python",
      "Fitting Parametric Models to Radio Interferometric Data with Automatic Differentiation in Python",
      "Fitter for Radio Interferometric Data with Autodiff in Python",
      "Fitting Radio Interferometric Data with Autodiff Gradients in Python",
      "Fitting Radio Interferometric Data with Automatic Differentiation for Python Users",
      "Fitting Radio Interferometric Data with Autodiff in a Python Visibility Modeler"
    ],
    "qwen": [
      "radiointerferometricdata",
      "radiointerferometricdata"
    ]
  },
  {
    "target": "LENS",
    "description": "Train a model on simulated images of galaxies to estimate ellipticities for weak lensing in the presence of image noise.",
    "locks": [
      "Noisy Shapes"
    ],
    "banned": [
      "Neural"
    ],
    "max_internal": 0,
    "astra": [
      "Learning Ellipticities from Noisy Shapes",
      "Learning Ellipticity from Noisy Shapes",
      "Lensing Ellipticities from Noisy Shapes",
      "Lensing Estimation from Noisy Shapes",
      "Lensing Estimators for Noisy Shapes",
      "Learning to Estimate Noisy Shapes",
      "Lensing Estimates from Noisy Shapes",
      "Lensed Ellipticities from Noisy Shapes"
    ],
    "qwen": [
      "Lens",
      "Lens-Shape",
      "Lens-Noise",
      "Lens-Shape-Noise",
      "Lens-Shape-Noise-El"
    ]
  },
  {
    "target": "DUST",
    "description": "Deblend far-infrared emission from overlapping dust sources by fitting spectral templates to multiband images.",
    "locks": [
      "Spectral Templates"
    ],
    "max_internal": 0,
    "astra": [
      "Deblending Using Spectral Templates",
      "Dust Unmixing with Spectral Templates",
      "Dust Unblending via Spectral Templates",
      "Decomposition Using Spectral Templates",
      "Dust Untangling with Spectral Templates",
      "Disentangling Using Spectral Templates"
    ],
    "qwen": [
      "dust",
      "dust",
      "dust",
      "dust",
      "dust",
      "dust",
      "dust",
      "dust",
      "dust",
      "dust"
    ]
  },
  {
    "target": "ORBIT",
    "description": "Fit optical light curves of eclipsing binaries to estimate orbital inclination and propagate photometric uncertainties.",
    "locks": [
      "Binary Inclinations"
    ],
    "banned": [
      "Optimal"
    ],
    "max_internal": 2,
    "astra": [
      "Optical Recovery of Binary Inclinations Through Eclipse Fitting",
      "Optical Retrieval of Binary Inclinations Through Light Curve Modeling",
      "Optical Recovery of Binary Inclinations with Tracked Photometric Uncertainties",
      "Optical Reconstruction of Binary Inclinations Through Eclipse Modeling",
      "Optical Light Curves for Recovering Binary Inclinations and Tracking Uncertainties",
      "Optical Photometry for Retrieving Binary Inclinations Through Eclipse Fits",
      "Optical Recovery of Binary Inclinations with a Tool for Error Propagation",
      "Optical Eclipse Fits for Recovering Binary Inclinations and Their Uncertainties",
      "Orbital Fits for Binary Inclinations Through Optical Photometry",
      "Optical Light Curve Analysis for Recovering Binary Inclinations Through Uncertainty Propagation"
    ],
    "qwen": [
      "Orbit",
      "Orbit",
      "Orbit",
      "Orbit",
      "Orbit",
      "Orbit",
      "Orbit",
      "Orbit",
      "Orbit",
      "Orbit"
    ]
  },
  {
    "target": "PULSE",
    "description": "Bring together observations of millisecond pulsars from several radio observatories to estimate pulse arrival times and display timing residuals.",
    "locks": [
      "Timing Residuals"
    ],
    "banned": [
      "Precision"
    ],
    "max_internal": null,
    "astra": [
      "Pulsar Timing Using Linked Sites for Estimating Arrival Times and Displaying Timing Residuals",
      "Pulsar Timing with Unified Radio Data for Linking Sites and Examining Timing Residuals",
      "Pulsar Timing Using Linked Observations from Several Radio Telescopes to Estimate Arrival Times and Plot Timing Residuals",
      "Pulsar Arrival Time Estimation and Display of Timing Residuals",
      "Pulsar Timing Across Observatories for Estimating Arrival Times and Viewing Timing Residuals",
      "Pulsar Timing with Unified Observations for Estimating Arrival Times and Plotting Timing Residuals",
      "Pulsar Timing from Multiple Sites with Estimates of Arrival Times and Plots of Timing Residuals",
      "Pulsar Timing with Linked Radio Sites for Examining Timing Residuals",
      "Pulsar Timing Across Radio Telescopes with Arrival Time Estimates and Timing Residuals",
      "Pulse Arrival Times and Timing Residuals for Millisecond Pulsars Across Observatories"
    ],
    "qwen": [
      "Pulse Residuals",
      "Pulse Residues",
      "Pulse Timing",
      "Pulse Residuals",
      "Pulse Residues",
      "Pulse Timing Residuals",
      "Pulse Residues",
      "Pulse Timing Residuals"
    ]
  },
  {
    "target": "MIST",
    "description": "Use infrared images of interstellar dust clouds to make maps of the temperatures of silicate grains.",
    "locks": [
      "Silicate Temperatures"
    ],
    "max_internal": 0,
    "astra": [
      "Mapping Interstellar Silicate Temperatures",
      "Maps of Interstellar Silicate Temperatures",
      "Measuring Interstellar Silicate Temperatures",
      "Measurements of Interstellar Silicate Temperatures",
      "Mapping Inferred Silicate Temperatures",
      "Maps of Inferred Silicate Temperatures",
      "Mapped Interstellar Silicate Temperatures",
      "Maps from Imaging of Silicate Temperatures"
    ],
    "qwen": [
      "Mist",
      "Mist"
    ]
  }
];
const beam = {
  target:"BEAM", locks:["Asteroid Masses"], max_internal:0,
  description:"We estimate asteroid masses with Bayesian inference from gravitational deflections during close encounters. An earlier paper estimated sizes from brightness. We do not.",
  original:"Brightness Estimates of Asteroid Masses",
  assessment:{
    original:{phrase:"Brightness Estimates of Asteroid Masses",faithful:false,reason:"Brightness was used to estimate sizes in an earlier paper. This project infers masses from deflections."},
    reviews:[
      {phrase:"Bayesian Estimates of Asteroid Masses",faithful:true,precision:3,clarity:4,flair:1,reason:"One word fixes the method and keeps the focus on the mass estimates. The close encounters remain implicit."},
      {phrase:"Bayesian Estimation of Asteroid Masses",faithful:true,precision:3,clarity:4,flair:0,reason:"Estimation emphasizes the process and sounds more formal."}
    ]
  }
};
