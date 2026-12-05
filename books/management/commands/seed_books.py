"""Management command to seed demo residents, textbooks, and borrow requests."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from books.models import Book, BorrowRequest

User = get_user_model()

DEMO_USERS = [
    {
        "username": "ananya",
        "email": "ananya.sharma@gradhall.edu",
        "first_name": "Ananya",
        "last_name": "Sharma",
        "password": "DemoPass123!",
        "department": "Computer Science (MSc)",
        "building": "Oak Wing, Apt 304",
        "bio": "ML researcher happy to lend algorithms, deep learning, and stats references.",
    },
    {
        "username": "marcus",
        "email": "marcus.chen@gradhall.edu",
        "first_name": "Marcus",
        "last_name": "Chen",
        "password": "DemoPass123!",
        "department": "Applied Mathematics (PhD)",
        "building": "Maple Wing, Apt 212",
        "bio": "Second-year PhD student collecting classic analysis and optimization texts.",
    },
    {
        "username": "priya",
        "email": "priya.nair@gradhall.edu",
        "first_name": "Priya",
        "last_name": "Nair",
        "password": "DemoPass123!",
        "department": "Electrical Engineering (MEng)",
        "building": "Cedar Wing, Apt 408",
        "bio": "Control systems and signal processing enthusiast; open to book swaps.",
    },
    {
        "username": "liam",
        "email": "liam.oconnor@gradhall.edu",
        "first_name": "Liam",
        "last_name": "O'Connor",
        "password": "DemoPass123!",
        "department": "Quantitative Economics (MSc)",
        "building": "Birch Wing, Apt 115",
        "bio": "Lending econometrics, micro theory, and exam prep guides to fellow residents.",
    },
    {
        "username": "sofia",
        "email": "sofia.rodriguez@gradhall.edu",
        "first_name": "Sofia",
        "last_name": "Rodriguez",
        "password": "DemoPass123!",
        "department": "Molecular Biology (PhD)",
        "building": "Oak Wing, Apt 509",
        "bio": "Biochem and cell biology grad student; happy to share lab manuals and references.",
    },
]

DEMO_BOOKS = [
    {
        "title": "Introduction to Algorithms",
        "author": "Thomas H. Cormen, Charles E. Leiserson, Ronald L. Rivest, Clifford Stein",
        "isbn": "978-0-262-04630-5",
        "edition": 4,
        "category": Book.Category.COMPUTER_SCIENCE,
        "description": "Hardcover CLRS 4th edition in great condition with light pencil annotations in the graph algorithms chapters.",
        "copies": 2,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "ananya",
    },
    {
        "title": "Pattern Recognition and Machine Learning",
        "author": "Christopher M. Bishop",
        "isbn": "978-0-387-31073-2",
        "edition": 1,
        "category": Book.Category.COMPUTER_SCIENCE,
        "description": "Essential Bayesian machine learning reference. Clean pages, ideal for probabilistic graphical models.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "ananya",
    },
    {
        "title": "Deep Learning",
        "author": "Ian Goodfellow, Yoshua Bengio, Aaron Courville",
        "isbn": "978-0-262-03561-3",
        "edition": 1,
        "category": Book.Category.COMPUTER_SCIENCE,
        "description": "MIT Press hardcover edition covering linear algebra review, regularization, CNNs, RNNs, and generative models.",
        "copies": 1,
        "status": Book.Status.RESERVED,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "ananya",
    },
    {
        "title": "Designing Data-Intensive Applications",
        "author": "Martin Kleppmann",
        "isbn": "978-1-449-37332-0",
        "edition": 1,
        "category": Book.Category.COMPUTER_SCIENCE,
        "description": "Comprehensive guide to distributed systems, replication, partitioning, and stream processing. Looking to swap for a compilers or OS text.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.SWAP,
        "owner": "ananya",
    },
    {
        "title": "Operating Systems: Three Easy Pieces",
        "author": "Remzi H. Arpaci-Dusseau, Andrea C. Arpaci-Dusseau",
        "isbn": "978-1-985-08659-3",
        "edition": 1,
        "category": Book.Category.COMPUTER_SCIENCE,
        "description": "Print edition of OSTEP covering virtualization, concurrency, and persistence. Great companion for systems quals.",
        "copies": 2,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "ananya",
    },
    {
        "title": "Artificial Intelligence: A Modern Approach",
        "author": "Stuart Russell, Peter Norvig",
        "isbn": "978-0-13-461099-3",
        "edition": 4,
        "category": Book.Category.COMPUTER_SCIENCE,
        "description": "4th edition covering search, constraint satisfaction, reinforcement learning, and multi-agent decision making.",
        "copies": 1,
        "status": Book.Status.BORROWED,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "priya",
    },
    {
        "title": "Structure and Interpretation of Computer Programs",
        "author": "Harold Abelson, Gerald Jay Sussman",
        "isbn": "0-262-51087-1",
        "edition": 2,
        "category": Book.Category.COMPUTER_SCIENCE,
        "description": "Classic MIT Scheme textbook (ISBN-10 paperback). Wonderful for programming language theory seminars.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.SWAP,
        "owner": "marcus",
    },
    {
        "title": "Linear Algebra Done Right",
        "author": "Sheldon Axler",
        "isbn": "978-3-031-41025-3",
        "edition": 4,
        "category": Book.Category.MATHEMATICS,
        "description": "Updated 4th edition with new chapters on singular value decomposition and multilinear algebra.",
        "copies": 2,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "marcus",
    },
    {
        "title": "Principles of Mathematical Analysis",
        "author": "Walter Rudin",
        "isbn": "978-0-07-054235-8",
        "edition": 3,
        "category": Book.Category.MATHEMATICS,
        "description": "Baby Rudin 3rd edition. Well-loved spine, completely intact and free of highlighting.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "marcus",
    },
    {
        "title": "Statistical Inference",
        "author": "George Casella, Roger L. Berger",
        "isbn": "978-0-534-24312-8",
        "edition": 2,
        "category": Book.Category.MATHEMATICS,
        "description": "Standard graduate mathematical statistics text. Includes my printed errata sheet tucked inside.",
        "copies": 1,
        "status": Book.Status.RESERVED,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "marcus",
    },
    {
        "title": "Convex Optimization",
        "author": "Stephen Boyd, Lieven Vandenberghe",
        "isbn": "978-0-521-83378-3",
        "edition": 1,
        "category": Book.Category.MATHEMATICS,
        "description": "Cambridge University Press hardcover. Essential for ML theory, duality, and interior-point methods.",
        "copies": 2,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "marcus",
    },
    {
        "title": "All of Statistics: A Concise Course in Statistical Inference",
        "author": "Larry Wasserman",
        "isbn": "978-0-387-40272-7",
        "edition": 1,
        "category": Book.Category.MATHEMATICS,
        "description": "Fast-paced bridge from probability to nonparametric inference and causal graphs. Open to swap for a Bayesian text.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.SWAP,
        "owner": "liam",
    },
    {
        "title": "Signals and Systems",
        "author": "Alan V. Oppenheim, Alan S. Willsky",
        "isbn": "978-0-13-814757-0",
        "edition": 2,
        "category": Book.Category.ENGINEERING,
        "description": "2nd edition hardcover covering Fourier, Laplace, and Z-transforms with extensive worked problems.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "priya",
    },
    {
        "title": "Feedback Control of Dynamic Systems",
        "author": "Gene F. Franklin, J. David Powell, Abbas Emami-Naeini",
        "isbn": "978-0-13-468571-7",
        "edition": 8,
        "category": Book.Category.ENGINEERING,
        "description": "Includes state-space design, root-locus, and frequency response chapters. Like-new condition.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "priya",
    },
    {
        "title": "Mechanics of Materials",
        "author": "Russell C. Hibbeler",
        "isbn": "978-0-13-431965-0",
        "edition": 10,
        "category": Book.Category.ENGINEERING,
        "description": "10th edition reference for stress analysis, torsion, and beam deflection. Happy to swap for finite element methods.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.SWAP,
        "owner": "priya",
    },
    {
        "title": "Introduction to Electrodynamics",
        "author": "David J. Griffiths",
        "isbn": "978-1-108-42041-9",
        "edition": 4,
        "category": Book.Category.NATURAL_SCIENCES,
        "description": "Cambridge 4th edition. Clear explanations of Maxwell's equations, potentials, and radiation.",
        "copies": 2,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "priya",
    },
    {
        "title": "Principles of Quantum Mechanics",
        "author": "R. Shankar",
        "isbn": "978-0-306-44790-7",
        "edition": 2,
        "category": Book.Category.NATURAL_SCIENCES,
        "description": "Self-contained graduate quantum mechanics textbook starting from linear vector spaces and path integrals.",
        "copies": 1,
        "status": Book.Status.BORROWED,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "marcus",
    },
    {
        "title": "Organic Chemistry",
        "author": "Jonathan Clayden, Nick Greeves, Stuart Warren",
        "isbn": "978-0-19-927029-3",
        "edition": 2,
        "category": Book.Category.NATURAL_SCIENCES,
        "description": "Mechanism-first organic chemistry textbook from Oxford University Press. Minor corner wear.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "sofia",
    },
    {
        "title": "Microeconomic Theory",
        "author": "Andreu Mas-Colell, Michael D. Whinston, Jerry R. Green",
        "isbn": "978-0-19-507340-9",
        "edition": 1,
        "category": Book.Category.ECONOMICS_FINANCE,
        "description": "MWG graduate microeconomics bible covering choice theory, game theory, and general equilibrium.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "liam",
    },
    {
        "title": "Econometric Analysis",
        "author": "William H. Greene",
        "isbn": "978-0-13-446136-6",
        "edition": 8,
        "category": Book.Category.ECONOMICS_FINANCE,
        "description": "8th edition reference for panel data, instrumental variables, GMM, and maximum likelihood estimation.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "liam",
    },
    {
        "title": "Options, Futures, and Other Derivatives",
        "author": "John C. Hull",
        "isbn": "978-0-13-693997-9",
        "edition": 11,
        "category": Book.Category.ECONOMICS_FINANCE,
        "description": "11th edition quantitative finance manual covering Black-Scholes-Merton, Greeks, and interest rate models.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.SWAP,
        "owner": "liam",
    },
    {
        "title": "Molecular Biology of the Cell",
        "author": "Bruce Alberts, Rebecca Heald, Alexander Johnson, David Morgan",
        "isbn": "978-0-393-88482-1",
        "edition": 7,
        "category": Book.Category.MEDICINE_BIO,
        "description": "7th edition heavy hardcover with full-color diagrams. Ideal for qualifying exam prep in cell signaling.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "sofia",
    },
    {
        "title": "Lehninger Principles of Biochemistry",
        "author": "David L. Nelson, Michael M. Cox",
        "isbn": "978-1-319-22800-2",
        "edition": 8,
        "category": Book.Category.MEDICINE_BIO,
        "description": "8th edition covering enzyme kinetics, metabolism, and molecular genetics. Clean, unmarked pages.",
        "copies": 2,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "sofia",
    },
    {
        "title": "The Structure of Scientific Revolutions",
        "author": "Thomas S. Kuhn",
        "isbn": "978-0-226-45812-0",
        "edition": 4,
        "category": Book.Category.HUMANITIES,
        "description": "50th anniversary edition with introductory essay by Ian Hacking. Required reading for philosophy of science.",
        "copies": 1,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "sofia",
    },
    {
        "title": "Official GRE Super Power Pack",
        "author": "Educational Testing Service",
        "isbn": "978-1-260-02639-9",
        "edition": 2,
        "category": Book.Category.EXAM_GUIDES,
        "description": "Complete 3-book ETS practice bundle with verbal, quantitative, and analytical writing drills. No answers circled.",
        "copies": 2,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.LEND,
        "owner": "liam",
    },
    {
        "title": "Cracking the Coding Interview",
        "author": "Gayle Laakmann McDowell",
        "isbn": "0-9847828-5-0",
        "edition": 6,
        "category": Book.Category.EXAM_GUIDES,
        "description": "6th edition (ISBN-10) with 189 technical interview problems and walkthroughs. Great for internship season.",
        "copies": 3,
        "status": Book.Status.AVAILABLE,
        "exchange_type": Book.ExchangeType.SWAP,
        "owner": "ananya",
    },
]


class Command(BaseCommand):
    help = "Seed the database with demo residents, 26 postgraduate books, and sample borrow requests."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing books and borrow requests before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            BorrowRequest.objects.all().delete()
            Book.objects.all().delete()
            self.stdout.write(self.style.WARNING("Cleared existing books and borrow requests."))

        users_by_username = {}
        created_users = 0
        for udata in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=udata["username"],
                defaults={
                    "email": udata["email"],
                    "first_name": udata["first_name"],
                    "last_name": udata["last_name"],
                },
            )
            if created:
                user.set_password(udata["password"])
                user.save()
                created_users += 1

            # Update Profile if accounts Profile signal/model is present
            if hasattr(user, "profile"):
                profile = user.profile
                changed = False
                for field in ("department", "building", "bio"):
                    if hasattr(profile, field) and not getattr(profile, field):
                        setattr(profile, field, udata[field])
                        changed = True
                if changed:
                    profile.save()

            users_by_username[user.username] = user

        books_by_isbn = {}
        created_books = 0
        for bdata in DEMO_BOOKS:
            owner = users_by_username[bdata["owner"]]
            book, created = Book.objects.get_or_create(
                isbn=bdata["isbn"],
                owner=owner,
                defaults={
                    "title": bdata["title"],
                    "author": bdata["author"],
                    "edition": bdata["edition"],
                    "category": bdata["category"],
                    "description": bdata["description"],
                    "copies": bdata["copies"],
                    "status": bdata["status"],
                    "exchange_type": bdata["exchange_type"],
                },
            )
            book.full_clean()
            books_by_isbn[bdata["isbn"]] = book
            if created:
                created_books += 1

        # Seed sample borrow requests demonstrating pending, accepted, and declined states
        sample_requests = [
            {
                "isbn": "978-0-262-04630-5",  # CLRS (ananya, available)
                "requester": "marcus",
                "status": BorrowRequest.Status.PENDING,
                "message": "Hi Ananya! Could I borrow CLRS for two weeks to review network flow proofs before my seminar?",
            },
            {
                "isbn": "978-1-449-37332-0",  # DDIA (ananya, swap)
                "requester": "priya",
                "status": BorrowRequest.Status.PENDING,
                "message": "Hey Ananya, I have a clean copy of Feedback Control or Signals & Systems if you'd like to swap for DDIA this month!",
            },
            {
                "isbn": "978-0-262-03561-3",  # Deep Learning (ananya, reserved)
                "requester": "liam",
                "status": BorrowRequest.Status.ACCEPTED,
                "message": "Hi Ananya, I am preparing a reading group presentation on VAEs and would love to borrow Deep Learning.",
            },
            {
                "isbn": "978-0-534-24312-8",  # Casella & Berger (marcus, reserved)
                "requester": "ananya",
                "status": BorrowRequest.Status.ACCEPTED,
                "message": "Hi Marcus, could I borrow Casella & Berger until Friday to check the sufficiency theorems?",
            },
            {
                "isbn": "978-0-19-507340-9",  # MWG (liam, available)
                "requester": "sofia",
                "status": BorrowRequest.Status.PENDING,
                "message": "Hello Liam! I'm auditing a game theory module this term — may I borrow MWG for a couple of weeks?",
            },
            {
                "isbn": "978-0-393-88482-1",  # Alberts (sofia, available)
                "requester": "ananya",
                "status": BorrowRequest.Status.DECLINED,
                "message": "Hi Sofia, could I borrow Molecular Biology of the Cell over the weekend for a bioinformatics project?",
            },
        ]

        created_requests = 0
        for rdata in sample_requests:
            book = books_by_isbn.get(rdata["isbn"])
            requester = users_by_username.get(rdata["requester"])
            if not book or not requester:
                continue
            exists = BorrowRequest.objects.filter(
                book=book,
                requester=requester,
                status=rdata["status"],
            ).exists()
            if not exists:
                BorrowRequest.objects.create(
                    book=book,
                    requester=requester,
                    message=rdata["message"],
                    status=rdata["status"],
                )
                created_requests += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeding complete: {created_users} new users, "
                f"{created_books} new books ({Book.objects.count()} total), "
                f"{created_requests} new borrow requests ({BorrowRequest.objects.count()} total)."
            )
        )
