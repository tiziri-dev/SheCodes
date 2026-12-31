# Déploiement — SheCodes

## 1. Architecture

- **Image Docker Hub** : `tiziridev/shecodes-edt` (tags `latest`, `v1.0`, `<sha du commit>`)
- **Environnement de déploiement** : VM Ubuntu 24.04 LTS (VMware Workstation Pro)
- **IP de la VM (réseau NAT)** : `192.168.15.128`
- **Dossier de déploiement** : `/opt/shecodes`
- **Compose de déploiement** : `docker-compose.deploy.yml` (image tirée de Docker Hub, pas de build local)
- **Exposition** : accès réseau local `http://192.168.15.128:8000`
- **Option d'exposition publique** : Cloudflare Tunnel (`cloudflared tunnel --url http://localhost:8000`), URLs éphémères (non retenue comme preuve principale)

## 2. Prérequis sur la VM

- Ubuntu 24.04 avec Docker et Docker Compose installés
- Utilisateur ajouté au groupe `docker` (`sudo usermod -aG docker $USER`)
- SSH activé (`sudo apt install -y openssh-server && sudo systemctl enable --now ssh`)

## 3. Déploiement (machine vierge)

```bash
sudo mkdir -p /opt/shecodes
sudo chown $USER:$USER /opt/shecodes
cd /opt/shecodes