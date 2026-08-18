# EVI Pro data input integrator

Documentation: **[Documentation/05_evi_pro_integrator/overview.md](../Documentation/05_evi_pro_integrator/overview.md)**

Downscales tract-level EV adoption to census blocks and sums EV counts by substation (Voronoi) for EVI-Pro Lite / SPEECh `fleet_size` input.

```bash
cd "EVI Pro data input integrator"
pip install pandas psutil tqdm
python aggregate_ev_by_substation.py
```

Inputs: [inputs/README.md](inputs/README.md)
