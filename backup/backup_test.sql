--
-- PostgreSQL database dump
--

\restrict YuJAjIOry3z14oUu2rgfPlG3IsW4RjIbccymEMIQ42FmbO0BlXUmwgiwl9KHtU4

-- Dumped from database version 15.20
-- Dumped by pg_dump version 15.20

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: cycle; Type: TYPE; Schema: public; Owner: shecodes
--

CREATE TYPE public.cycle AS ENUM (
    'ingenieur',
    'lmd'
);


ALTER TYPE public.cycle OWNER TO shecodes;

--
-- Name: role_utilisateur; Type: TYPE; Schema: public; Owner: shecodes
--

CREATE TYPE public.role_utilisateur AS ENUM (
    'etudiant',
    'enseignant',
    'scolarite',
    'responsable_departement',
    'admin'
);


ALTER TYPE public.role_utilisateur OWNER TO shecodes;

--
-- Name: type_salle; Type: TYPE; Schema: public; Owner: shecodes
--

CREATE TYPE public.type_salle AS ENUM (
    'amphi',
    'td',
    'tp',
    'laboratoire'
);


ALTER TYPE public.type_salle OWNER TO shecodes;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: admins; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.admins (
    id integer NOT NULL,
    niveau_acces character varying(100)
);


ALTER TABLE public.admins OWNER TO shecodes;

--
-- Name: creneaux; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.creneaux (
    id integer NOT NULL,
    jour_semaine character varying(20) NOT NULL,
    heure_debut time without time zone NOT NULL,
    heure_fin time without time zone NOT NULL,
    CONSTRAINT ck_creneau_heure_fin_apres_debut CHECK ((heure_fin > heure_debut))
);


ALTER TABLE public.creneaux OWNER TO shecodes;

--
-- Name: creneaux_id_seq; Type: SEQUENCE; Schema: public; Owner: shecodes
--

CREATE SEQUENCE public.creneaux_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.creneaux_id_seq OWNER TO shecodes;

--
-- Name: creneaux_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: shecodes
--

ALTER SEQUENCE public.creneaux_id_seq OWNED BY public.creneaux.id;


--
-- Name: enseignants; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.enseignants (
    id integer NOT NULL,
    grade character varying(100),
    specialite character varying(150),
    charge_horaire_max double precision,
    voeux json
);


ALTER TABLE public.enseignants OWNER TO shecodes;

--
-- Name: etudiants; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.etudiants (
    id integer NOT NULL,
    groupe_id integer
);


ALTER TABLE public.etudiants OWNER TO shecodes;

--
-- Name: groupes; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.groupes (
    id integer NOT NULL,
    section_id integer NOT NULL,
    code character varying(50) NOT NULL,
    effectif integer NOT NULL,
    CONSTRAINT ck_groupe_effectif_positif CHECK ((effectif > 0))
);


ALTER TABLE public.groupes OWNER TO shecodes;

--
-- Name: groupes_id_seq; Type: SEQUENCE; Schema: public; Owner: shecodes
--

CREATE SEQUENCE public.groupes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.groupes_id_seq OWNER TO shecodes;

--
-- Name: groupes_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: shecodes
--

ALTER SEQUENCE public.groupes_id_seq OWNED BY public.groupes.id;


--
-- Name: modules; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.modules (
    id integer NOT NULL,
    code character varying(50) NOT NULL,
    intitule character varying(200) NOT NULL,
    semestre character varying(20) NOT NULL,
    volume_horaire_prevu double precision NOT NULL,
    type_salle_requis public.type_salle NOT NULL,
    equipements_requis json,
    CONSTRAINT ck_module_volume_horaire_positif CHECK ((volume_horaire_prevu >= (0)::double precision))
);


ALTER TABLE public.modules OWNER TO shecodes;

--
-- Name: modules_id_seq; Type: SEQUENCE; Schema: public; Owner: shecodes
--

CREATE SEQUENCE public.modules_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.modules_id_seq OWNER TO shecodes;

--
-- Name: modules_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: shecodes
--

ALTER SEQUENCE public.modules_id_seq OWNED BY public.modules.id;


--
-- Name: promotions; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.promotions (
    id integer NOT NULL,
    code character varying(50) NOT NULL,
    cycle public.cycle NOT NULL,
    filiere character varying(120) NOT NULL,
    niveau character varying(50) NOT NULL,
    annee_universitaire character varying(20) NOT NULL
);


ALTER TABLE public.promotions OWNER TO shecodes;

--
-- Name: promotions_id_seq; Type: SEQUENCE; Schema: public; Owner: shecodes
--

CREATE SEQUENCE public.promotions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.promotions_id_seq OWNER TO shecodes;

--
-- Name: promotions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: shecodes
--

ALTER SEQUENCE public.promotions_id_seq OWNED BY public.promotions.id;


--
-- Name: responsables_departement; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.responsables_departement (
    id integer NOT NULL,
    departement character varying(150)
);


ALTER TABLE public.responsables_departement OWNER TO shecodes;

--
-- Name: salles; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.salles (
    id integer NOT NULL,
    numero character varying(50) NOT NULL,
    bloc character varying(50) NOT NULL,
    type_salle public.type_salle NOT NULL,
    capacite integer NOT NULL,
    equipements json,
    CONSTRAINT ck_salle_capacite_positive CHECK ((capacite > 0))
);


ALTER TABLE public.salles OWNER TO shecodes;

--
-- Name: salles_id_seq; Type: SEQUENCE; Schema: public; Owner: shecodes
--

CREATE SEQUENCE public.salles_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.salles_id_seq OWNER TO shecodes;

--
-- Name: salles_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: shecodes
--

ALTER SEQUENCE public.salles_id_seq OWNED BY public.salles.id;


--
-- Name: scolarites; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.scolarites (
    id integer NOT NULL,
    service character varying(150)
);


ALTER TABLE public.scolarites OWNER TO shecodes;

--
-- Name: sections; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.sections (
    id integer NOT NULL,
    promotion_id integer NOT NULL,
    code character varying(50) NOT NULL,
    effectif integer NOT NULL,
    CONSTRAINT ck_section_effectif_positif CHECK ((effectif > 0))
);


ALTER TABLE public.sections OWNER TO shecodes;

--
-- Name: sections_id_seq; Type: SEQUENCE; Schema: public; Owner: shecodes
--

CREATE SEQUENCE public.sections_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.sections_id_seq OWNER TO shecodes;

--
-- Name: sections_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: shecodes
--

ALTER SEQUENCE public.sections_id_seq OWNED BY public.sections.id;


--
-- Name: utilisateurs; Type: TABLE; Schema: public; Owner: shecodes
--

CREATE TABLE public.utilisateurs (
    id integer NOT NULL,
    matricule character varying(50) NOT NULL,
    nom character varying(100) NOT NULL,
    prenom character varying(100) NOT NULL,
    email character varying(255) NOT NULL,
    mot_de_passe_hash character varying(255) NOT NULL,
    role public.role_utilisateur NOT NULL,
    actif boolean NOT NULL
);


ALTER TABLE public.utilisateurs OWNER TO shecodes;

--
-- Name: utilisateurs_id_seq; Type: SEQUENCE; Schema: public; Owner: shecodes
--

CREATE SEQUENCE public.utilisateurs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.utilisateurs_id_seq OWNER TO shecodes;

--
-- Name: utilisateurs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: shecodes
--

ALTER SEQUENCE public.utilisateurs_id_seq OWNED BY public.utilisateurs.id;


--
-- Name: creneaux id; Type: DEFAULT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.creneaux ALTER COLUMN id SET DEFAULT nextval('public.creneaux_id_seq'::regclass);


--
-- Name: groupes id; Type: DEFAULT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.groupes ALTER COLUMN id SET DEFAULT nextval('public.groupes_id_seq'::regclass);


--
-- Name: modules id; Type: DEFAULT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.modules ALTER COLUMN id SET DEFAULT nextval('public.modules_id_seq'::regclass);


--
-- Name: promotions id; Type: DEFAULT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.promotions ALTER COLUMN id SET DEFAULT nextval('public.promotions_id_seq'::regclass);


--
-- Name: salles id; Type: DEFAULT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.salles ALTER COLUMN id SET DEFAULT nextval('public.salles_id_seq'::regclass);


--
-- Name: sections id; Type: DEFAULT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.sections ALTER COLUMN id SET DEFAULT nextval('public.sections_id_seq'::regclass);


--
-- Name: utilisateurs id; Type: DEFAULT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.utilisateurs ALTER COLUMN id SET DEFAULT nextval('public.utilisateurs_id_seq'::regclass);


--
-- Data for Name: admins; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.admins (id, niveau_acces) FROM stdin;
\.


--
-- Data for Name: creneaux; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.creneaux (id, jour_semaine, heure_debut, heure_fin) FROM stdin;
\.


--
-- Data for Name: enseignants; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.enseignants (id, grade, specialite, charge_horaire_max, voeux) FROM stdin;
\.


--
-- Data for Name: etudiants; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.etudiants (id, groupe_id) FROM stdin;
\.


--
-- Data for Name: groupes; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.groupes (id, section_id, code, effectif) FROM stdin;
\.


--
-- Data for Name: modules; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.modules (id, code, intitule, semestre, volume_horaire_prevu, type_salle_requis, equipements_requis) FROM stdin;
\.


--
-- Data for Name: promotions; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.promotions (id, code, cycle, filiere, niveau, annee_universitaire) FROM stdin;
\.


--
-- Data for Name: responsables_departement; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.responsables_departement (id, departement) FROM stdin;
\.


--
-- Data for Name: salles; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.salles (id, numero, bloc, type_salle, capacite, equipements) FROM stdin;
\.


--
-- Data for Name: scolarites; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.scolarites (id, service) FROM stdin;
\.


--
-- Data for Name: sections; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.sections (id, promotion_id, code, effectif) FROM stdin;
\.


--
-- Data for Name: utilisateurs; Type: TABLE DATA; Schema: public; Owner: shecodes
--

COPY public.utilisateurs (id, matricule, nom, prenom, email, mot_de_passe_hash, role, actif) FROM stdin;
1	ADM001	yasmine	ys	admin@gmail.com	$pbkdf2-sha256$29000$WAuB8P7/39tba41RylmLkQ$AxSw3WYLEteMuuA5CqxZU/bFhucqFRDJQCpsZFGbXeM	admin	t
\.


--
-- Name: creneaux_id_seq; Type: SEQUENCE SET; Schema: public; Owner: shecodes
--

SELECT pg_catalog.setval('public.creneaux_id_seq', 1, false);


--
-- Name: groupes_id_seq; Type: SEQUENCE SET; Schema: public; Owner: shecodes
--

SELECT pg_catalog.setval('public.groupes_id_seq', 1, false);


--
-- Name: modules_id_seq; Type: SEQUENCE SET; Schema: public; Owner: shecodes
--

SELECT pg_catalog.setval('public.modules_id_seq', 1, false);


--
-- Name: promotions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: shecodes
--

SELECT pg_catalog.setval('public.promotions_id_seq', 1, false);


--
-- Name: salles_id_seq; Type: SEQUENCE SET; Schema: public; Owner: shecodes
--

SELECT pg_catalog.setval('public.salles_id_seq', 1, false);


--
-- Name: sections_id_seq; Type: SEQUENCE SET; Schema: public; Owner: shecodes
--

SELECT pg_catalog.setval('public.sections_id_seq', 1, false);


--
-- Name: utilisateurs_id_seq; Type: SEQUENCE SET; Schema: public; Owner: shecodes
--

SELECT pg_catalog.setval('public.utilisateurs_id_seq', 1, true);


--
-- Name: admins admins_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.admins
    ADD CONSTRAINT admins_pkey PRIMARY KEY (id);


--
-- Name: creneaux creneaux_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.creneaux
    ADD CONSTRAINT creneaux_pkey PRIMARY KEY (id);


--
-- Name: enseignants enseignants_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.enseignants
    ADD CONSTRAINT enseignants_pkey PRIMARY KEY (id);


--
-- Name: etudiants etudiants_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.etudiants
    ADD CONSTRAINT etudiants_pkey PRIMARY KEY (id);


--
-- Name: groupes groupes_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.groupes
    ADD CONSTRAINT groupes_pkey PRIMARY KEY (id);


--
-- Name: modules modules_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.modules
    ADD CONSTRAINT modules_pkey PRIMARY KEY (id);


--
-- Name: promotions promotions_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.promotions
    ADD CONSTRAINT promotions_pkey PRIMARY KEY (id);


--
-- Name: responsables_departement responsables_departement_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.responsables_departement
    ADD CONSTRAINT responsables_departement_pkey PRIMARY KEY (id);


--
-- Name: salles salles_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.salles
    ADD CONSTRAINT salles_pkey PRIMARY KEY (id);


--
-- Name: scolarites scolarites_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.scolarites
    ADD CONSTRAINT scolarites_pkey PRIMARY KEY (id);


--
-- Name: sections sections_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.sections
    ADD CONSTRAINT sections_pkey PRIMARY KEY (id);


--
-- Name: creneaux uq_creneau_jour_horaire; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.creneaux
    ADD CONSTRAINT uq_creneau_jour_horaire UNIQUE (jour_semaine, heure_debut, heure_fin);


--
-- Name: groupes uq_groupe_section_code; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.groupes
    ADD CONSTRAINT uq_groupe_section_code UNIQUE (section_id, code);


--
-- Name: salles uq_salle_numero_bloc; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.salles
    ADD CONSTRAINT uq_salle_numero_bloc UNIQUE (numero, bloc);


--
-- Name: sections uq_section_promotion_code; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.sections
    ADD CONSTRAINT uq_section_promotion_code UNIQUE (promotion_id, code);


--
-- Name: utilisateurs utilisateurs_pkey; Type: CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.utilisateurs
    ADD CONSTRAINT utilisateurs_pkey PRIMARY KEY (id);


--
-- Name: ix_creneaux_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_creneaux_id ON public.creneaux USING btree (id);


--
-- Name: ix_creneaux_jour_semaine; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_creneaux_jour_semaine ON public.creneaux USING btree (jour_semaine);


--
-- Name: ix_etudiants_groupe_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_etudiants_groupe_id ON public.etudiants USING btree (groupe_id);


--
-- Name: ix_groupes_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_groupes_id ON public.groupes USING btree (id);


--
-- Name: ix_groupes_section_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_groupes_section_id ON public.groupes USING btree (section_id);


--
-- Name: ix_modules_code; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE UNIQUE INDEX ix_modules_code ON public.modules USING btree (code);


--
-- Name: ix_modules_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_modules_id ON public.modules USING btree (id);


--
-- Name: ix_modules_semestre; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_modules_semestre ON public.modules USING btree (semestre);


--
-- Name: ix_promotions_code; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE UNIQUE INDEX ix_promotions_code ON public.promotions USING btree (code);


--
-- Name: ix_promotions_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_promotions_id ON public.promotions USING btree (id);


--
-- Name: ix_salles_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_salles_id ON public.salles USING btree (id);


--
-- Name: ix_salles_type_salle; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_salles_type_salle ON public.salles USING btree (type_salle);


--
-- Name: ix_sections_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_sections_id ON public.sections USING btree (id);


--
-- Name: ix_sections_promotion_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_sections_promotion_id ON public.sections USING btree (promotion_id);


--
-- Name: ix_utilisateurs_email; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE UNIQUE INDEX ix_utilisateurs_email ON public.utilisateurs USING btree (email);


--
-- Name: ix_utilisateurs_id; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_utilisateurs_id ON public.utilisateurs USING btree (id);


--
-- Name: ix_utilisateurs_matricule; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE UNIQUE INDEX ix_utilisateurs_matricule ON public.utilisateurs USING btree (matricule);


--
-- Name: ix_utilisateurs_role; Type: INDEX; Schema: public; Owner: shecodes
--

CREATE INDEX ix_utilisateurs_role ON public.utilisateurs USING btree (role);


--
-- Name: admins admins_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.admins
    ADD CONSTRAINT admins_id_fkey FOREIGN KEY (id) REFERENCES public.utilisateurs(id) ON DELETE CASCADE;


--
-- Name: enseignants enseignants_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.enseignants
    ADD CONSTRAINT enseignants_id_fkey FOREIGN KEY (id) REFERENCES public.utilisateurs(id) ON DELETE CASCADE;


--
-- Name: etudiants etudiants_groupe_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.etudiants
    ADD CONSTRAINT etudiants_groupe_id_fkey FOREIGN KEY (groupe_id) REFERENCES public.groupes(id) ON DELETE SET NULL;


--
-- Name: etudiants etudiants_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.etudiants
    ADD CONSTRAINT etudiants_id_fkey FOREIGN KEY (id) REFERENCES public.utilisateurs(id) ON DELETE CASCADE;


--
-- Name: groupes groupes_section_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.groupes
    ADD CONSTRAINT groupes_section_id_fkey FOREIGN KEY (section_id) REFERENCES public.sections(id) ON DELETE CASCADE;


--
-- Name: responsables_departement responsables_departement_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.responsables_departement
    ADD CONSTRAINT responsables_departement_id_fkey FOREIGN KEY (id) REFERENCES public.utilisateurs(id) ON DELETE CASCADE;


--
-- Name: scolarites scolarites_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.scolarites
    ADD CONSTRAINT scolarites_id_fkey FOREIGN KEY (id) REFERENCES public.utilisateurs(id) ON DELETE CASCADE;


--
-- Name: sections sections_promotion_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: shecodes
--

ALTER TABLE ONLY public.sections
    ADD CONSTRAINT sections_promotion_id_fkey FOREIGN KEY (promotion_id) REFERENCES public.promotions(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict YuJAjIOry3z14oUu2rgfPlG3IsW4RjIbccymEMIQ42FmbO0BlXUmwgiwl9KHtU4

