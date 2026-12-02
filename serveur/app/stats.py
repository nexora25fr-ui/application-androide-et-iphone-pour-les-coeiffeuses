"""Compteurs de fréquentation des boutiques et des vitrines de salons, par jour.

Anonymes : on compte des visites (fiche ouverte) et des apparitions dans les résultats de
recherche, sans enregistrer qui regarde. Ils servent aux tableaux de bord des vendeurs et des
salons (`app.tableau`). Un compteur qui échoue ne doit jamais faire échouer la page demandée.
"""
import logging
from datetime import date, timedelta

from sqlalchemy import Date, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db import Base

logger = logging.getLogger("carnet.stats")
CIBLES = ("boutique", "salon")
APPARITIONS_MAX = 20  # seules les premières fiches d'une liste comptent comme « vues »


class Vue(Base):
    __tablename__ = "carnet_vues"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cible: Mapped[str] = mapped_column(String(8))
    cible_id: Mapped[int] = mapped_column(Integer, index=True)
    jour: Mapped[date] = mapped_column(Date, index=True)
    visites: Mapped[int] = mapped_column(Integer, default=0)
    apparitions: Mapped[int] = mapped_column(Integer, default=0)


def compter(db: Session, cible: str, ids, champ: str = "visites") -> None:
    """Ajoute 1 au compteur du jour de chaque fiche (sans doublon), puis enregistre."""
    ids = list(dict.fromkeys(i for i in ids if i))[:APPARITIONS_MAX]
    if not ids or cible not in CIBLES or champ not in ("visites", "apparitions"):
        return
    try:
        jour = date.today()
        lignes = {v.cible_id: v for v in db.scalars(select(Vue).where(Vue.cible == cible, Vue.jour == jour, Vue.cible_id.in_(ids)))}
        for i in ids:
            v = lignes.get(i)
            if v is None:
                v = Vue(cible=cible, cible_id=i, jour=jour, visites=0, apparitions=0)
                db.add(v)
            setattr(v, champ, (getattr(v, champ) or 0) + 1)
        db.commit()
    except Exception:  # noqa: BLE001 — une statistique perdue n'est pas grave
        db.rollback()
        logger.exception("Compteur de visites non enregistré")


def resume(db: Session, cible: str, cible_id: int, jours: int) -> dict:
    """Totaux et série jour par jour (du plus ancien au plus récent) sur les `jours` derniers jours."""
    debut = date.today() - timedelta(days=jours - 1)
    par_jour = {j: (v or 0, a or 0) for j, v, a in db.execute(
        select(Vue.jour, func.sum(Vue.visites), func.sum(Vue.apparitions))
        .where(Vue.cible == cible, Vue.cible_id == cible_id, Vue.jour >= debut).group_by(Vue.jour))}
    serie = [{"jour": (debut + timedelta(days=k)).isoformat(),
              "visites": int(par_jour.get(debut + timedelta(days=k), (0, 0))[0]),
              "apparitions": int(par_jour.get(debut + timedelta(days=k), (0, 0))[1])} for k in range(jours)]
    return {"visites": sum(s["visites"] for s in serie), "apparitions": sum(s["apparitions"] for s in serie), "serie": serie}
